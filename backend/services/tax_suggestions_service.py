"""Educational FY 2026-27 regime comparison and suggestions, for the owner's invite-only pilot.

On only while ``config.pilot_preview_active`` (PILOT_PREVIEW_FEATURES with invite-only sign-up).
Inputs are kept as immutable TaxRevision rows (kind ``pilot_inputs``), which the privacy export
and account deletion already cover. The estimate is recomputed on every read, never stored, so a
rule change is picked up without stale saved figures. No filing, no sharing, no model call.
"""
from uuid import uuid4
from fastapi import HTTPException
from backend.core.config import config
from backend.core.limits import reserve
from backend.finance.ledger import atomic, lock_owner
from backend.models.models import TaxRevision
from engines.tax import estimate_fy2026_27 as rules

CASE = 'pilot-tax-inputs'
KIND = 'pilot_inputs'


def enabled():
    if not config.pilot_preview_active:
        raise HTTPException(404, 'Resource not found.')


def _latest(db, owner):
    return (db.query(TaxRevision).filter_by(user_id=owner, case_id=CASE, kind=KIND)
            .order_by(TaxRevision.revision.desc()).first())


def capability(db, owner):
    """disabled | empty | data, the same shape as the household capability."""
    if not config.pilot_preview_active:
        return {'feature': 'tax_suggestions', 'state': 'disabled',
                'notice': 'Tax suggestions are not available in this build.'}
    return {'feature': 'tax_suggestions', 'state': 'data' if _latest(db, owner) else 'empty'}


def _can_invest(db, owner):
    from backend.services.finance_snapshot_service import current_snapshot
    from engines.advice import contribution_eligibility
    snapshot = current_snapshot(db, owner)
    if snapshot is None:
        return None
    amount = contribution_eligibility(snapshot=snapshot).available_paise
    return None if amount is None else amount > 0


def _prefill(db, owner):
    from backend.services.profile_service import ProfileService
    profile = ProfileService(db).get(owner)
    if not profile:
        return {}
    out = {}
    if profile.age:
        out['age'] = profile.age
    if profile.monthly_income_paise:
        # Take-home pay times 12 is only a starting point: the form asks for gross salary.
        out['annual_salary_paise'] = profile.monthly_income_paise * 12
    return out


def view(db, owner):
    enabled()
    row = _latest(db, owner)
    if row is None:
        return {'state': 'empty', 'revision': 0, 'inputs': None, 'prefill': _prefill(db, owner),
                'estimate': None, 'label': rules.LABEL}
    return {'state': 'data', 'revision': row.revision, 'inputs': row.data['inputs'],
            'saved_at': row.created_at.isoformat(), 'prefill': {},
            'estimate': rules.estimate(row.data['inputs'], can_invest=_can_invest(db, owner)),
            'label': rules.LABEL}


def saved_estimate(db, owner):
    """For the analysis PDF: the estimate from saved inputs, or None. Never raises when switched off."""
    if not config.pilot_preview_active:
        return None
    row = _latest(db, owner)
    return None if row is None else rules.estimate(row.data['inputs'], can_invest=_can_invest(db, owner))


@atomic
def save(db, owner, payload):
    enabled()
    lock_owner(db, owner, bump=False)
    request = payload.model_dump(mode='json')
    prior = db.query(TaxRevision).filter_by(user_id=owner, operation_key=payload.idempotency_key).first()
    if prior:
        if prior.request != request:
            raise HTTPException(409, 'Idempotency key reused with different input.')
        return view(db, owner)
    before = _latest(db, owner)
    if (before.revision if before else 0) != payload.expected_revision:
        raise HTTPException(409, 'Your tax details changed elsewhere; reload before saving.')
    reserve(db, owner, 'analysis', 1, config.ANALYSIS_DAILY_LIMIT)
    db.add(TaxRevision(id=str(uuid4()), user_id=owner, case_id=CASE, kind=KIND,
                       revision=payload.expected_revision + 1, operation_key=payload.idempotency_key,
                       request=request, data={'inputs': payload.inputs.model_dump(mode='json'),
                                              'rule_version': rules.RULE_VERSION}))
    db.commit()
    return view(db, owner)
