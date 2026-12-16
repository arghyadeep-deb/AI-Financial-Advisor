"""Immutable monthly observed facts, evidence and full account revision vectors."""
import calendar
import csv
from datetime import date, timedelta
import io
import json
from uuid import uuid4
from fastapi import HTTPException
from backend.models.models import (StatementAccount, StatementImport, LedgerEntry, LedgerLink,
    LedgerEvidence, MonthlyReport)
from backend.finance.ledger import atomic, lock_owner, metrics
from backend.services.statement_service import owned

RULE_VERSION = 'ledger.v2'


def debt_payments(facts):
    """EMIs and loan repayments paid out (positive paise). Older snapshots lack the key."""
    if facts.get('debt_payment_paise') is not None:
        return facts['debt_payment_paise']
    return (facts.get('principal_paise') or 0) + (facts.get('unsplit_debt_paise') or 0)


def cash_remaining(facts):
    """Money in minus spending minus debt payments: what was actually left."""
    return facts['income_paise'] - facts['spending_paise'] - debt_payments(facts)


def vector(db, owner):
    return {a.id: [a.revision, a.link_revision] for a in db.query(StatementAccount).filter_by(user_id=owner).order_by(StatementAccount.id)}


def coverage(db, owner, account, start, end):
    intervals = db.query(StatementImport).filter_by(user_id=owner, account_id=account, state='completed').all()
    verified, unverified = set(), set()
    for job in intervals:
        if not job.start_date or not job.end_date:
            continue
        day = max(start, date.fromisoformat(job.start_date))
        last = min(end, date.fromisoformat(job.end_date))
        while day <= last:
            (verified if job.difference_paise == 0 else unverified).add(day.isoformat())
            day += timedelta(days=1)
    expected = (end-start).days + 1
    gaps = []
    day = start
    while day <= end:
        if day.isoformat() not in verified:
            gaps.append(day.isoformat())
        day += timedelta(days=1)
    return {'verified_days': len(verified), 'unverified_days': len(unverified - verified),
        'required_days': expected, 'complete': len(verified) == expected, 'missing_verified_dates': gaps}


@atomic
def create(db, owner, payload):
    selected = sorted(set(payload.account_ids))
    if len(selected) != len(payload.account_ids):
        raise HTTPException(422, 'Repeated account in scope.')
    for identity in selected:
        owned(db, StatementAccount, owner, identity)
    lock_owner(db, owner, bump=False)
    current = vector(db, owner)
    if current != payload.expected_vector:
        raise HTTPException(409, 'Account or link revisions changed; reload scope vector.')
    year, month = map(int, payload.month.split('-'))
    try:
        start = date(year, month, 1)
        end = date(year, month, calendar.monthrange(year, month)[1])
    except ValueError as exc:
        raise HTTPException(422, 'Invalid calendar month.') from exc
    entries = db.query(LedgerEntry).filter(LedgerEntry.user_id == owner, LedgerEntry.account_id.in_(selected),
        LedgerEntry.active.is_(True), LedgerEntry.posting_date >= start.isoformat(), LedgerEntry.posting_date <= end.isoformat()).order_by(LedgerEntry.id).all()
    links = db.query(LedgerLink).filter_by(user_id=owner, active=True).all()
    scopes = {identity: coverage(db, owner, identity, start, end) for identity in selected}
    facts = metrics(entries, links)
    from backend.services import planning_service as planning
    categories = planning.category_spending(entries, links,
        lambda identity: db.query(LedgerEntry).filter_by(user_id=owner, id=identity).first())
    restatement = None
    if payload.restatement_refund_ids and not payload.restates_report_id:
        raise HTTPException(422, 'Refund restatement requires the original report identity.')
    if payload.restates_report_id:
        if not payload.restatement_reason:
            raise HTTPException(422, 'An explicit restatement reason is required.')
        original = read(db, owner, payload.restates_report_id)
        if original['month'] != payload.month or original['snapshot']['account_ids'] != selected:
            raise HTTPException(422, 'Restatement must retain the original month and account scope.')
        if len(set(payload.restatement_refund_ids)) != len(payload.restatement_refund_ids):
            raise HTTPException(422, 'Repeated refund in restatement.')
        adjustments = []
        for identity in payload.restatement_refund_ids:
            link = owned(db, LedgerLink, owner, identity)
            left = owned(db, LedgerEntry, owner, link.left_id)
            right = owned(db, LedgerEntry, owner, link.right_id)
            if not link.active or link.kind != 'refund' or left.id not in {e.id for e in entries} or right.posting_date <= end.isoformat():
                raise HTTPException(422, 'Restatement needs a confirmed later refund of a scoped purchase.')
            facts['spending_paise'] -= link.amount_paise
            adjustment_categories = planning.category_spending([right], [link], lambda _: left)
            for category, value in adjustment_categories.items():
                categories[category] = categories.get(category, 0)+value
            adjustments.append({'link_id': link.id, 'amount_paise': link.amount_paise,
                                'purchase_entry_id': left.id, 'credit_entry_id': right.id,
                                'credit_source': {'entry_id': right.id, 'posting_date': right.posting_date,
                                    'amount_paise': right.amount_paise, 'revision': right.revision,
                                    'evidence': [{'import_id': e.import_id, 'row_id': e.row_id} for e in
                                        db.query(LedgerEvidence).filter_by(user_id=owner, entry_id=right.id, active=True)]}})
        facts['recognized_surplus_paise'] = facts['income_paise']-facts['spending_paise']
        facts['cash_remaining_paise'] = cash_remaining(facts)
        facts['shortfall_paise'] = max(0, -facts['recognized_surplus_paise'])
        facts['eligible_contribution_paise'] = 0 if facts['shortfall_paise'] else None
        facts['affordability_status'] = 'deficit' if facts['shortfall_paise'] else 'unavailable'
        restatement = {'original_report_id': original['id'], 'adjustments': adjustments,
                       'reason': payload.restatement_reason, 'actor_id': owner,
                       'basis': 'explicit_later_refunds; original_cash_movement_unchanged'}
    sources = []
    for entry in entries:
        evidence = db.query(LedgerEvidence).filter_by(user_id=owner, entry_id=entry.id, active=True).all()
        sources.append({'entry_id': entry.id, 'account_id': entry.account_id, 'posting_date': entry.posting_date,
            'amount_paise': entry.amount_paise, 'description': entry.description, 'components': entry.components,
            'origin': entry.origin,
            'revision': entry.revision, 'evidence': [{'import_id': e.import_id, 'row_id': e.row_id} for e in evidence]})
    snapshot = {'metrics': facts, 'coverage': scopes, 'selected_scope_complete': all(c['complete'] for c in scopes.values()),
        'household_coverage': 'undeclared_inventory', 'account_ids': selected, 'sources': sources,
        'links': [{'id': l.id, 'left_id': l.left_id, 'right_id': l.right_id, 'kind': l.kind,
                   'amount_paise': l.amount_paise} for l in links if any(e.id in (l.left_id, l.right_id) for e in entries)],
        'narrative_status': 'deterministic', 'narrative': 'Observed account activity; affordability requires verified future commitments and liquidity.'}
    snapshot['planning_vector'] = planning.vector(db, owner)
    snapshot['budget'] = planning.budget_snapshot(db, owner, payload.month, categories)
    snapshot['confirmed_obligations'] = [planning.describe(r) for r in planning.active_rows(db, owner, 'obligation')]
    snapshot['receivables'] = planning.receivables(db, owner)
    snapshot['restatement'] = restatement
    snapshot['card_support'] = 'canonical_ledger_only; no_card_statement_adapter'
    # The ledger cannot establish owned holdings, cost basis or complete debt
    # balances; never add observed transfers or future projections to net worth.
    snapshot['net_worth'] = {'status': 'unavailable', 'value_paise': None,
        'reason': 'owned_dated_holdings_debt_balances_and_complete_inventory_required'}
    previous_month = (start-timedelta(days=1)).strftime('%Y-%m')
    previous = db.query(MonthlyReport).filter_by(user_id=owner, month=previous_month).order_by(
        MonthlyReport.created_at.desc(), MonthlyReport.id.desc()).all()
    previous = next((r for r in previous if r.snapshot['account_ids'] == selected), None)
    comparable = bool(previous and not read(db, owner, previous.id)['stale'] and
                      previous.snapshot['selected_scope_complete'] and snapshot['selected_scope_complete'] and
                      previous.snapshot['metrics']['classification_complete'] and facts['classification_complete'])
    snapshot['comparison'] = {'status': 'available' if comparable else 'unavailable',
        'previous_report_id': previous.id if previous else None,
        'reason': None if comparable else 'current_verified_reports_for_both_months_required',
        'changes_paise': {key: facts[key]-previous.snapshot['metrics'][key]
            for key in ('income_paise', 'spending_paise', 'recognized_surplus_paise')} if comparable else {}}
    included_ids = {e.id for e in entries}
    snapshot['out_of_scope_link_ids'] = [l.id for l in links if (l.left_id in included_ids) != (l.right_id in included_ids)]
    from agents.monthly_finance_explanation import explain
    snapshot.update(explain(snapshot))
    # Recheck entire vector before insertion. Locking serializes concurrent account writes.
    if current != vector(db, owner):
        raise HTTPException(409, 'Sources changed during report calculation.')
    report = MonthlyReport(id=str(uuid4()), user_id=owner, month=payload.month, rule_version=RULE_VERSION,
        vector=current, snapshot=snapshot)
    db.add(report)
    from backend.services.notification_service import schedule
    from backend.models.models import utcnow
    schedule(db, owner, report.id, 'report_ready', utcnow())
    db.commit()
    return read(db, owner, report.id)


def read(db, owner, report_id):
    report = owned(db, MonthlyReport, owner, report_id)
    from backend.services import planning_service as planning
    return {'id': report.id, 'month': report.month, 'rule_version': report.rule_version, 'vector': report.vector,
        'stale': report.rule_version != RULE_VERSION or report.vector != vector(db, owner) or
                 report.snapshot.get('planning_vector', {}) != planning.vector(db, owner),
        'snapshot': report.snapshot, 'created_at': report.created_at}


def export_csv(db, owner, report_id):
    report = read(db, owner, report_id)
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    extended = report['rule_version'] != 'ledger.v1'
    header = ['report_id', 'rule_version', 'entry_id', 'posting_date', 'amount_paise', 'description']
    writer.writerow(header + (['row_type', 'spending_adjustment_paise', 'account_id', 'metric',
                              'value', 'details_json'] if extended else []))

    def safe(value):
        # Only free text is escaped; signed integer paise remain numeric.
        if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
            return "'" + value
        return value

    def detail(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'))

    def summary(kind, metric='', value='', account_id='', details=None):
        writer.writerow([report['id'], report['rule_version'], '', '', '', '', kind, '',
                         account_id, safe(metric), safe(value), detail(details)])

    for source in report['snapshot']['sources']:
        description = safe(source['description'])
        row = [report['id'], report['rule_version'], source['entry_id'], source['posting_date'], source['amount_paise'], description]
        writer.writerow(row + (['source', '', source['account_id'], '', '',
                                detail({key: source[key] for key in ('components', 'evidence', 'revision', 'origin') if key in source})]
                               if extended else []))
    for adjustment in (report['snapshot'].get('restatement') or {}).get('adjustments', []):
        writer.writerow([report['id'], report['rule_version'], adjustment['credit_entry_id'],
                         adjustment.get('credit_source', {}).get('posting_date', ''), '',
                         'Confirmed later refund: '+adjustment['link_id'], 'restatement', -adjustment['amount_paise']] +
                        (['', '', '', detail(adjustment)] if extended else []))
    if extended:
        # Export persisted facts only. Current staleness is available via GET;
        # it must not change the bytes of an immutable historical export.
        snapshot = report['snapshot']
        summary('report', details={'csv_schema': 'monthly-report.v2', 'month': report['month'],
            'vector': report['vector'], 'account_ids': snapshot['account_ids'],
            'selected_scope_complete': snapshot['selected_scope_complete'],
            'household_coverage': snapshot['household_coverage'],
            'narrative': snapshot.get('narrative'), 'narrative_status': snapshot.get('narrative_status'),
            'planning_vector': snapshot.get('planning_vector'), 'budget': snapshot.get('budget'),
            'restatement': snapshot.get('restatement')})
        for name, value in sorted(snapshot['metrics'].items()):
            summary('metric', name, '' if value is None else
                    ('true' if value else 'false') if isinstance(value, bool) else value,
                    details={'status': 'unknown' if value is None else 'observed'})
        for identity, scope in sorted(snapshot['coverage'].items()):
            summary('coverage', account_id=identity, details=scope)
        for category, amount in sorted(snapshot.get('budget', {}).get('actual_paise', {}).items()):
            summary('category', category, amount, details={'unit': 'paise', 'basis': 'budget.actual_paise'})
        for link in snapshot.get('links', []):
            summary('link', details=link)
    return stream.getvalue()


def pdf_money(paise):
    """Format exact integer minor units, preserving unknown and Indian grouping."""
    if paise is None:
        return 'Unknown'
    if type(paise) is not int:
        raise ValueError('PDF money requires integer paise.')
    rupees, fraction = divmod(abs(paise), 100)
    digits = str(rupees)
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    return ('-' if paise < 0 else '') + '₹' + ','.join(groups) + f'.{fraction:02d}'


def export_pdf(db, owner, report_id):
    """Private receipt of a persisted, current snapshot; never recalculate facts."""
    report = read(db, owner, report_id)  # Ownership before renderer or bytes.
    snapshot = report['snapshot']
    # POST creates immutable MonthlyReport rows atomically; there is no draft
    # lifecycle/column. Honor explicit non-final metadata fail-closed if present.
    if snapshot.get('status', 'finalized') != 'finalized':
        raise HTTPException(409, 'PDF export requires a finalized report snapshot.')
    if report['stale']:
        raise HTTPException(409, 'Report snapshot is stale. Generate a new report before exporting PDF.')

    from datetime import datetime, timezone
    from pathlib import Path
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle

    font_name = 'MonthlyReportDejaVuSans'
    if font_name not in pdfmetrics.getRegisteredFontNames():
        font = TTFont(font_name, str(Path(__file__).resolve().parents[1] / 'assets/fonts/DejaVuSans.ttf'))
        if 0x20B9 not in font.face.charToGlyph:
            raise RuntimeError('Monthly report font lacks the Indian rupee glyph.')
        pdfmetrics.registerFont(font)
    body = ParagraphStyle('ReceiptBody', fontName=font_name, fontSize=9, leading=14,
                          alignment=TA_LEFT, spaceAfter=5, splitLongWords=True)
    cell = ParagraphStyle('ReceiptCell', parent=body, fontSize=7, leading=11)
    table_intro = ParagraphStyle('ReceiptTableIntro', parent=body, keepWithNext=True)
    heading = ParagraphStyle('ReceiptHeading', parent=body, fontSize=13, leading=18,
                             spaceBefore=14, spaceAfter=7, keepWithNext=True)
    title = ParagraphStyle('ReceiptTitle', parent=body, fontSize=20, leading=26, spaceAfter=12)
    story = []

    def paragraph(value, style=body):
        return Paragraph(escape(str(value)), style)

    def line(value, style=body):
        story.append(paragraph(value, style))

    def timestamp(value):
        # SQLite can return naive UTC for a timezone-aware persisted column.
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat(timespec='seconds')

    line(f"Monthly report - {report['month']}", title)
    line('Account scope: ' + ', '.join(snapshot['account_ids']))
    line('Observed account activity. Historical surplus alone is not available to invest.')
    line('Coverage', heading)
    line('Selected scope complete: ' + ('Yes' if snapshot['selected_scope_complete'] else 'No'))
    line('Household coverage: ' + snapshot['household_coverage'])
    for identity, scope in sorted(snapshot['coverage'].items()):
        line(f"Account {identity}: {scope['verified_days']}/{scope['required_days']} verified days; "
             f"{scope['unverified_days']} unverified days")
        line('Missing verified dates: ' + (', '.join(scope['missing_verified_dates']) or 'None'))

    facts = snapshot['metrics']
    line('Cash summary', heading)
    line(f"Money in: {pdf_money(facts['income_paise'])}")
    line(f"Spending: {pdf_money(facts['spending_paise'])}")
    line(f"Debt payments (EMIs): {pdf_money(debt_payments(facts))}")
    line(f"Cash remaining: {pdf_money(cash_remaining(facts))}")
    line('Totals', heading)
    for name, value in sorted(snapshot['metrics'].items()):
        label = name.removesuffix('_paise').replace('_', ' ').capitalize()
        display = pdf_money(value) if name.endswith('_paise') else (
            'Unknown' if value is None else ('Yes' if value else 'No') if isinstance(value, bool) else str(value))
        line(f'{label}: {display}')
    line('Net worth balance: ' + pdf_money(snapshot.get('net_worth', {}).get('value_paise')))
    line('Categories', heading)
    categories = snapshot.get('budget', {}).get('actual_paise', {})
    for category, amount in sorted(categories.items()):
        line(f'{category}: {pdf_money(amount)}')
    if not categories:
        line('No categorized spending recorded in this snapshot.')

    sources = snapshot['sources']
    line('Transactions summary', heading)
    line(f'Recorded transactions: {len(sources)}', table_intro if sources else body)
    if sources:
        rows = [[paragraph(x) for x in ('Date / source', 'Account / description', 'Signed amount')]]
        for source in sources:
            rows.append([[paragraph(source['posting_date'], cell), paragraph(source['entry_id'], cell),
                          paragraph(f"Revision {source['revision']}", cell)],
                         [paragraph(source['account_id'], cell), paragraph(source['description'], cell)],
                         paragraph(pdf_money(source['amount_paise']), cell)])
        table = LongTable(rows, colWidths=[180, 215, 104], repeatRows=1, hAlign='LEFT')
        table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
            ('LINEBELOW', (0, 0), (-1, -1), 0.4, colors.HexColor('#cccccc')),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(table)
    restatement = snapshot.get('restatement')
    if restatement:
        line('Restatement', heading)
        line('Original report: ' + restatement['original_report_id'])
        line('Reason: ' + restatement['reason'])
        for adjustment in restatement['adjustments']:
            line(f"Confirmed later refund {adjustment['link_id']}: {pdf_money(-adjustment['amount_paise'])} spending adjustment")
    line('Source revisions', heading)
    line('Report identifier: ' + report['id'])
    line('Rule version: ' + report['rule_version'])
    line('Account / link revision vector: ' + json.dumps(report['vector'], sort_keys=True))
    line('Planning revision vector: ' + json.dumps(snapshot.get('planning_vector'), sort_keys=True))
    line('Snapshot created at: ' + timestamp(report['created_at']))
    line('Generated at: ' + timestamp(datetime.now(timezone.utc)))
    story.append(Spacer(1, 8))
    stream = io.BytesIO()
    document = SimpleDocTemplate(stream, pagesize=A4, rightMargin=48, leftMargin=48,
                                 topMargin=42, bottomMargin=42, title=f"Monthly report - {report['month']}",
                                 author='Advisor')

    def footer(canvas, doc):
        canvas.setFont(font_name, 8)
        canvas.drawString(48, 24, f"Monthly report - {report['month']}")
        canvas.drawRightString(A4[0] - 48, 24, f'Page {doc.page}')

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()
