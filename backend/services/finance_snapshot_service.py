"""Dashboard and Chat share the same explicitly dated ledger FinanceSnapshot.

Historical observed flows never establish positive investment capacity. Profile
values remain labelled declarations; reports never claim verified net worth.
"""
import hashlib
import json
from dataclasses import replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from backend.models.models import MonthlyReport
from backend.services.profile_service import ProfileService, snapshot_for, ProfileIncomplete
from backend.services import monthly_report_service as reports
from fastapi import HTTPException
from engines.cashflow import (FinanceSnapshot, build_snapshot, emergency_gap_paise, EMERGENCY_MONTHS,
                              RULE_VERSION as CASHFLOW_RULE_VERSION)
from engines.precedence import Candidate, resolve, RULE_VERSION as PRECEDENCE_RULE_VERSION

CONTRACT_VERSION = 'finance-snapshot.v1'
_FINGERPRINT_EXCLUDED = {'snapshot_id', 'created_at', 'as_of'}


def fingerprint(snapshot):
    """Stable ID of the facts, source revision vector and rule versions (not wall-clock time)."""
    data = snapshot.to_dict() if hasattr(snapshot, 'to_dict') else dict(snapshot)
    body = {k: v for k, v in data.items() if k not in _FINGERPRINT_EXCLUDED}
    raw = json.dumps(body, sort_keys=True, separators=(',', ':'), default=str)
    return 'fs1-' + hashlib.sha256(raw.encode()).hexdigest()[:32]


def require_current_snapshot(db, owner, expected_snapshot_id):
    """Refuse a request made against an out-of-date snapshot instead of silently applying it."""
    if not expected_snapshot_id:
        return
    snap = current_snapshot(db, owner)
    current = snap.snapshot_id if snap else None
    if expected_snapshot_id != current:
        raise HTTPException(409, {'code': 'stale_snapshot', 'expected_snapshot_id': expected_snapshot_id,
                                  'current_snapshot_id': current,
                                  'message': 'The financial snapshot changed. Reload it and try again.'})


def _ledger_conflicts(profile, facts, report, used='ledger'):
    """Profile declarations versus observed ledger facts: reported side by side, never summed.

    ``used`` names the figure the snapshot really uses: 'ledger' when the imported month replaced the
    profile, 'profile' when the month is not used yet. The note on screen must match the numbers shown.
    """
    rows = []
    for metric, declared, observed in (
            ('income_paise', getattr(profile, 'monthly_income_paise', None), facts['income_paise']),
            ('expenses_paise', getattr(profile, 'monthly_expenses_paise', None), facts['spending_paise'])):
        picked = resolve([Candidate('user_declared', declared), Candidate('ledger', observed)])
        used_paise, used_source = picked.value_paise, picked.source
        if used == 'profile' and declared is not None:
            used_paise, used_source = declared, 'user_declared'
        rows.append({'metric': metric, 'period': report.month, 'ledger_paise': observed,
                     'ledger_source_type': 'ledger', 'ledger_source_id': report.id,
                     'profile_paise': declared, 'profile_source_type': 'user_declared',
                     'profile_source_id': getattr(profile, 'revision', None) if profile else None,
                     'used_paise': used_paise, 'used_source': used_source,
                     'conflict': picked.conflict, 'combined': False,
                     'status': 'profile_unknown' if declared is None else
                               'conflict' if picked.conflict else 'agree'})
    return rows


def _seal(snapshot):
    versions = {'cashflow': CASHFLOW_RULE_VERSION, 'precedence': PRECEDENCE_RULE_VERSION,
                **snapshot.rule_versions}
    sealed = replace(snapshot, rule_versions=versions)
    return replace(sealed, snapshot_id=fingerprint(sealed))


def partial_profile_snapshot(profile):
    """Retain independent known flow facts without calculating missing balances.

    This is an unavailable-capacity view, not a replacement affordability rule.
    Analysis still requires snapshot_for's complete calculation inputs.
    """
    income, expenses = profile.monthly_income_paise, profile.monthly_expenses_paise
    if income is None or expenses is None:
        return None
    savings, investments, debts = (profile.existing_savings_paise,
                                   profile.existing_investments_paise, profile.existing_debts_paise)
    missing = [name for name, value in (
        ('existing_savings', savings), ('existing_investments', investments), ('existing_debts', debts),
        ('monthly_debt_payment', profile.monthly_debt_payment_paise if debts != 0 else 0),
        ('credit_score', profile.credit_score)) if value is None]
    now = datetime.now(timezone.utc)
    reason = 'Investment capacity is unavailable; confirm the missing financial inputs first: ' + ', '.join(missing) + '.'
    return FinanceSnapshot(owner_id=profile.user_id, profile_revision=profile.revision,
        income_paise=income, expenses_paise=expenses, surplus_paise=income-expenses,
        shortfall_paise=max(0, expenses-income), savings_paise=savings, investments_paise=investments,
        debt_balance_paise=debts, monthly_debt_payment_paise=profile.monthly_debt_payment_paise,
        emergency_target_paise=expenses*EMERGENCY_MONTHS,
        emergency_gap_paise=emergency_gap_paise(savings, expenses) if savings is not None else None,
        reserve_funding_paise=None, flow_capacity_paise=None, available_contribution_paise=None,
        contribution_status='unavailable', contribution_reason=reason, credit_score=profile.credit_score,
        status='partial', missing_inputs=missing, as_of=now.date().isoformat(), created_at=now.isoformat(),
        metric_provenance={'income': 'user_declared', 'expenses': 'user_declared', 'surplus': 'derived',
                           'shortfall': 'derived', 'available_contribution': 'unavailable',
                           'emergency_gap': 'unavailable' if savings is None else 'derived'},
        source_revision_vector={'profile_revision': profile.revision})


_MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
           'October', 'November', 'December')


def month_label(month):
    """'2026-11' -> 'November 2026'; anything else is returned unchanged."""
    try:
        year, number = str(month).split('-')[:2]
        return _MONTHS[int(number) - 1] + ' ' + year
    except (ValueError, IndexError):
        return str(month)


_MISSING_LABELS = {
    'credit_score': 'credit score', 'monthly_debt_payment': 'monthly EMI or debt payment',
    'monthly_credit_spend': 'monthly card spend', 'existing_savings': 'savings', 'existing_investments':
    'existing investments', 'existing_debts': 'total debt', 'profile': 'saved profile',
    'forward_flow': 'expected income and bills for the coming months',
    'eligible_liquid_cash': 'how much of your cash is free to use',
    'household_inventory': 'confirmed household finances',
}


def missing_label(key):
    """Plain words for a missing input key."""
    return _MISSING_LABELS.get(str(key), str(key).replace('_', ' '))


def source_note(snapshot):
    """One plain sentence on where the snapshot's figures come from, for chat, reports and exports."""
    data = snapshot.to_dict() if hasattr(snapshot, 'to_dict') else dict(snapshot or {})
    coverage = str(data.get('coverage') or '')
    month = month_label((data.get('source_revision_vector') or {}).get('ledger_month') or data.get('as_of') or '')
    if coverage.startswith('observed_ledger'):
        note = 'Income and spending come from your imported bank entries for ' + month + '.'
        if 'partial_or_unverified' in coverage:
            note += ' Some rows in that month still need a category, so treat these totals as rough.'
        if 'stale_sources' in coverage:
            note += ' Entries changed after this month was summed up; refresh the monthly report.'
        return note
    note = 'Figures come from your saved profile, not from bank records.'
    if 'ledger_month_unverified' in coverage:
        note += (' Your imported entries for ' + month + ' are not used yet because some rows still need a '
                 'category or a matching transfer (for example cash withdrawals or a card bill payment).')
    return note


def sources_changed(db, owner, snapshot):
    """Invalidate stored consumers when ledger appears or its source vector changes."""
    if not snapshot:
        return False
    source = snapshot.get('source_revision_vector', {})
    report_id = source.get('ledger_report_id')
    if report_id:
        seen = source.get('seen')
        if not isinstance(seen, dict):
            return reports.read(db, owner, report_id)['stale']  # snapshot made before 'seen' was kept
        from backend.services import planning_service as planning
        latest = db.query(MonthlyReport.id).filter_by(user_id=owner).order_by(
            MonthlyReport.month.desc(), MonthlyReport.created_at.desc(), MonthlyReport.id.desc()).first()
        if latest is None or latest[0] != report_id:
            return True  # a newer monthly report now drives the figures, or this one was removed
        return (seen.get('accounts') != reports.vector(db, owner)
                or seen.get('planning') != planning.vector(db, owner)
                or seen.get('report_stale') != reports.read(db, owner, report_id)['stale'])
    return db.query(MonthlyReport.id).filter_by(user_id=owner).first() is not None


def ledger_contribution_reason(month, shortfall_paise):
    """Why the safe-to-invest amount is what it is once a fully categorised imported month is in use.

    The rule (``current_snapshot``): the newest imported month, when every row has a category and every
    selected account is in it, replaces the profile's income and expenses. A safe-to-invest amount is never
    worked out from bank entries, past or current month, so it is unknown; only a shortfall makes it zero.
    The profile's savings, debts and EMI payments are still used.
    """
    lead = (f'Income and spending for {month} come from your imported bank entries, and they replace the '
            'income and expenses in your profile. ')
    # Worded so that no sentence reads as an instruction to invest (engines.advice.incompatible_instruction).
    if shortfall_paise:
        return lead + 'Spending was more than income that month, so there is nothing to invest.'
    return lead + ('Advisor does not work out a monthly investment amount from bank entries, because the money '
                   'left over in one month does not show what you can set aside every month. So that amount, and '
                   'the goal checks that use it, show as unknown while your figures come from imported bank '
                   "entries. Your profile's savings, debts and EMIs still count.")


def current_snapshot(db, owner):
    profile = ProfileService(db).get(owner)
    try:
        base = snapshot_for(profile) if profile else None
    except ProfileIncomplete:
        base = partial_profile_snapshot(profile)
    report = db.query(MonthlyReport).filter_by(user_id=owner).order_by(
        MonthlyReport.month.desc(), MonthlyReport.created_at.desc(), MonthlyReport.id.desc()).first()
    if report is None:
        return _seal(base) if base is not None else None
    view = reports.read(db, owner, report.id)
    facts = report.snapshot['metrics']
    profile_based = base is not None
    if base is None:
        # No profile: balances and the reserve are UNKNOWN, never zero.
        base = replace(build_snapshot({'income_paise': 0, 'expenses_paise': 0}, owner_id=owner),
            savings_paise=None, investments_paise=None, debt_balance_paise=None, emergency_gap_paise=None,
            reserve_funding_paise=None, monthly_debt_payment_paise=None, credit_score=None, profile_revision=None,
            emergency_target_paise=facts['spending_paise']*EMERGENCY_MONTHS,
            missing_inputs=['profile', 'existing_savings', 'existing_investments', 'existing_debts', 'credit_score'],
            metric_provenance={'emergency_gap': 'unavailable', 'investments': 'unavailable',
                               'credit_score': 'unavailable'},
            source_revision_vector={'profile_revision': None})
    today = datetime.now(ZoneInfo('Asia/Kolkata')).date()
    historic = report.month != today.strftime('%Y-%m')
    verified = report.snapshot['selected_scope_complete'] and facts['classification_complete']
    from backend.services import planning_service as planning
    ledger_vector = {'ledger_report_id': report.id, 'ledger_month': report.month, 'accounts': report.vector,
                     'planning': report.snapshot.get('planning_vector', {}),
                     # What the sources looked like when this snapshot was taken. A report that was already
                     # out of date then is not a reason to call a fresh analysis out of date.
                     'seen': {'report_stale': bool(view['stale']), 'rule_version': report.rule_version,
                              'accounts': reports.vector(db, owner), 'planning': planning.vector(db, owner)}}
    if not verified and profile_based:
        # A month with untagged or unlinked rows would show income or spending as zero. Keep the
        # saved profile figures in charge and say plainly why the imported month is not used yet.
        return _seal(replace(base, coverage=base.coverage + ';ledger_month_unverified',
            metric_provenance={**base.metric_provenance, 'ledger_month': 'unverified_not_used'},
            source_revision_vector={**base.source_revision_vector, **ledger_vector},
            rule_versions={'ledger_report': report.rule_version},
            source_conflicts=_ledger_conflicts(profile, facts, report, used='profile')))
    labels = ['observed_ledger', 'household_inventory_unconfirmed']
    if historic:
        labels.append('historical_month')
    if view['stale']:
        labels.append('stale_sources')
    if not verified:
        labels.append('partial_or_unverified')
    reason = ledger_contribution_reason(month_label(report.month), facts['shortfall_paise'])
    return _seal(replace(base, income_paise=facts['income_paise'], expenses_paise=facts['spending_paise'],
        surplus_paise=facts['recognized_surplus_paise'], shortfall_paise=facts['shortfall_paise'],
        flow_capacity_paise=None, available_contribution_paise=0 if facts['shortfall_paise'] else None,
        contribution_status='none' if facts['shortfall_paise'] else 'unavailable',
        contribution_reason=reason, status='partial', coverage=';'.join(labels), as_of=report.month,
        missing_inputs=list(dict.fromkeys(base.missing_inputs+['forward_flow', 'eligible_liquid_cash', 'household_inventory'])),
        metric_provenance={**base.metric_provenance, 'income': 'observed_ledger', 'expenses': 'observed_ledger',
                           'emergency_gap': 'profile_estimate_not_ledger_verified',
                           'available_contribution': 'unavailable_from_historical_surplus'},
        source_revision_vector={'profile_revision': base.profile_revision, **ledger_vector},
        rule_versions={'ledger_report': report.rule_version},
        source_conflicts=_ledger_conflicts(profile, facts, report)))
