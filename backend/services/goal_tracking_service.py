"""Goal tracking for the owner's invite-only pilot (``config.pilot_preview_active``).

Reads the user's active planning goals and the canonical cash-flow snapshot, and checks each goal
with ``engines.goal_tracking``. Nothing is stored: the check is recomputed on every read, so a
changed goal or profile is picked up at once. No model call, no payment, no product.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from backend.core.config import config
from engines import goal_tracking as rules

FEATURE = 'goal_tracking'
DISABLED_NOTICE = 'Goal tracking is not available in this build.'
LEDGER_NEXT_STEP = ("Your income and spending now come from an imported bank month, and Advisor does not work out "
                    "a monthly investment amount from bank entries, so it cannot check this goal while your figures "
                    "come from imported bank entries.")


def active():
    return bool(config.pilot_preview_active)


def enabled():
    if not active():
        raise HTTPException(404, 'Resource not found.')


def today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()


def _goals(db, owner):
    from backend.services import planning_service as store
    return [{**r.data, 'id': r.resource_id} for r in store.active_rows(db, owner, 'goal')]


def capability(db, owner):
    """disabled | empty | data, the same shape as the tax suggestions and household capabilities."""
    if not active():
        return {'feature': FEATURE, 'state': 'disabled', 'notice': DISABLED_NOTICE}
    return {'feature': FEATURE, 'state': 'data' if _goals(db, owner) else 'empty'}


def compute(db, owner, as_of=None):
    """The tracking result, whatever the switch says (callers check ``active`` first)."""
    from backend.services.finance_snapshot_service import current_snapshot
    from engines.advice import contribution_eligibility
    goals = _goals(db, owner)
    snapshot = current_snapshot(db, owner)
    next_step = rules.PROFILE_NEXT_STEP
    if snapshot is not None and snapshot.coverage.startswith('observed_ledger'):
        # The profile may be complete; the figures come from an imported bank month instead.
        next_step = LEDGER_NEXT_STEP
    if snapshot is None:
        room, reason, gap, reserve, shortfall = None, 'complete your profile first', None, None, 0
    else:
        # The same checked safe-to-invest amount (available_contribution_paise) every other section uses.
        eligibility = contribution_eligibility(snapshot=snapshot)
        room, reason = eligibility.available_paise, eligibility.reason
        gap, reserve, shortfall = snapshot.emergency_gap_paise, snapshot.reserve_funding_paise, snapshot.shortfall_paise
    return rules.track(goals, as_of or today(), room, emergency_gap_paise=gap,
                       reserve_funding_paise=reserve, shortfall_paise=shortfall or 0, room_reason=reason,
                       room_next_step=next_step)


def view(db, owner, as_of=None):
    enabled()
    result = compute(db, owner, as_of)
    return {'feature': FEATURE, 'state': 'data' if result['goals'] else 'empty', **result}


def checked_summary(db, owner):
    """The checked tracking for chat, or None when switched off, on any error, or with no goals."""
    if not active():
        return None
    try:
        result = compute(db, owner)
    except Exception:
        return None
    return result if result['goals'] else None


def no_saved_goals(db, owner):
    """True only while goal tracking is on and the owner has no goal saved in Plan; False on any error."""
    if not active():
        return False
    try:
        return not _goals(db, owner)
    except Exception:
        return False
