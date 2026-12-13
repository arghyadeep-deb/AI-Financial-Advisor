"""Goal tracking: is each saved goal on track, and what monthly amount does it need?

Pure and deterministic. Inputs are only figures Advisor already holds or checks:
the goal's declared target amount, target date, amount already set aside, priority
and (when the goal is in today's rupees) the user's own inflation assumption, plus
the checked monthly safe-to-invest amount (``available_contribution_paise``) from the
canonical cash-flow snapshot.

No investment growth is assumed (0% return): planning goals only allow a 0% return
(``backend.schemas.planning.Goal.annual_return_bps``), so there is no other figure to use.

Money is integer paise throughout, kept to whole rupees so the shown figures are the
figures compared: amounts still needed are rounded up to the next rupee, amounts
available (set aside, safe to invest) are rounded down, so the check never looks
better than the exact paise would.

How goals share the monthly amount: the same way as ``engines.planning.goal_requirements``.
Goals are checked in priority order (priority 1 first); each goal can count only the part
of the safe-to-invest amount that higher-priority goals have not already used. The result
also gives the combined monthly need of all goals next to the total safe-to-invest amount.
"""
from datetime import date
from decimal import Decimal, ROUND_CEILING, localcontext

RULE_VERSION = 'goal-tracking.v1'

ON_TRACK = 'on_track'
NEEDS_MORE = 'needs_more'
DATE_PASSED = 'date_passed'
MISSING_DETAILS = 'missing_details'

STATUS_LABEL = {
    ON_TRACK: 'On track',
    NEEDS_MORE: 'Needs more each month',
    DATE_PASSED: 'Target date passed',
    MISSING_DETAILS: 'Missing details',
}

SPLIT_RULE = 'priority_order'
RUPEE = 100

_MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def inr(paise):
    """Whole rupees with Indian digit grouping, half up: 27200000 paise -> '₹2,72,000'."""
    value = int(paise)
    rupees = (abs(value) + RUPEE // 2) // RUPEE
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ','.join(groups + [tail])
    return ('-' if value < 0 and rupees else '') + '₹' + digits


def _up(paise):
    """Round up to a whole rupee, in paise."""
    return -(-int(paise) // RUPEE) * RUPEE


def _down(paise):
    """Round down to a whole rupee, in paise (never below zero)."""
    return max(0, int(paise)) // RUPEE * RUPEE


def _day(value):
    return f'{value.day} {_MONTHS[value.month - 1]} {value.year}'


def months_left(target_date, as_of):
    """Saving months up to the target date, counted as in engines.planning.goal_requirements."""
    return max(0, (target_date.year - as_of.year) * 12 + target_date.month - as_of.month
               + (target_date.day > as_of.day))


def _parse_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _future_target_paise(goal, months):
    target = int(goal.get('target_paise') or 0)
    inflation = int(goal.get('inflation_bps') or 0)
    if goal.get('value_basis') == 'present' and inflation and months:
        with localcontext() as ctx:
            ctx.prec = 40
            target = int((Decimal(target) * (1 + Decimal(inflation) / 10000) ** (Decimal(months) / 12))
                         .to_integral_value(rounding=ROUND_CEILING))
    return target


def _percent(bps):
    text = f'{Decimal(int(bps)) / 100:f}'
    return (text.rstrip('0').rstrip('.') if '.' in text else text) + '%'


# What to do when the safe-to-invest amount is not known yet. The default fits a profile that is not complete;
# callers pass another when the reason lies elsewhere (e.g. figures taken from an imported bank month).
PROFILE_NEXT_STEP = 'Complete your income, expenses, savings and debt payment in Profile.'


def track(goals, as_of, monthly_room_paise, *, emergency_gap_paise=None, reserve_funding_paise=None,
          shortfall_paise=0, room_reason=None, room_next_step=PROFILE_NEXT_STEP):
    """Check each goal against the checked monthly safe-to-invest amount.

    ``monthly_room_paise`` is the checked safe-to-invest amount a month; ``None`` means it is not
    known yet. Goals share it in priority order (see the module docstring).
    """
    room = None if monthly_room_paise is None else _down(monthly_room_paise)
    room_left = room
    rows = []
    ordered = sorted(goals, key=lambda g: (int(g.get('priority') or 1), str(g.get('label') or ''), str(g.get('id'))))
    for goal in ordered:
        row, used = _track_one(goal, as_of, room_left, room_next_step)
        rows.append(row)
        if room_left is not None:
            room_left -= used
    combined = sum(r['required_monthly_paise'] or 0 for r in rows)
    counts = {}
    for row in rows:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    result = {
        'rule_version': RULE_VERSION,
        'as_of': as_of.isoformat(),
        'assumed_annual_return_percent': 0,
        'split_rule': SPLIT_RULE,
        'monthly_room_paise': room,
        'monthly_room_left_paise': room_left,
        'combined_required_monthly_paise': combined,
        'combined_gap_monthly_paise': None if room is None else max(0, combined - room),
        'goals': rows,
        'counts': counts,
    }
    result['notes'] = _notes(result, room_reason, emergency_gap_paise, reserve_funding_paise, shortfall_paise)
    result['summary'] = summary_line(result)
    return result


def _missing(base, reason, note):
    return {**base, 'status': MISSING_DETAILS, 'status_label': STATUS_LABEL[MISSING_DETAILS],
            'reason': reason, 'note': note}


def _track_one(goal, as_of, room_left, room_next_step=PROFILE_NEXT_STEP):
    """One goal's row, and how much of the monthly safe-to-invest amount it uses."""
    label = str(goal.get('label') or 'Goal')
    priority = int(goal.get('priority') or 1)
    target_paise = goal.get('target_paise')
    deadline = _parse_date(goal.get('target_date'))
    saved = _down(goal.get('allocated_paise') or 0)
    base = {'id': goal.get('id'), 'label': label, 'priority': priority,
            'target_date': deadline.isoformat() if deadline else None,
            'saved_paise': saved, 'target_paise': None, 'remaining_paise': None, 'months_left': None,
            'required_monthly_paise': None, 'room_for_goal_paise': None, 'more_needed_monthly_paise': None,
            'inflation_percent': None, 'assumed_annual_return_percent': 0, 'maths': []}
    if not target_paise:
        return _missing(base, 'target_amount_missing', 'Add a target amount to this goal to check it.'), 0
    if deadline is None:
        return _missing(base, 'target_date_missing', 'Add a target date to this goal to check it.'), 0

    months = months_left(deadline, as_of)
    target = _up(_future_target_paise(goal, months))
    remaining = max(0, target - saved)
    maths = []
    if goal.get('value_basis') == 'present' and int(goal.get('inflation_bps') or 0) and months:
        base['inflation_percent'] = float(Decimal(int(goal['inflation_bps'])) / 100)
        maths.append(f"Your target of {inr(_up(target_paise))} is in today's rupees. With your own inflation "
                     f"assumption of {_percent(goal['inflation_bps'])} a year it becomes {inr(target)} "
                     f'by {_day(deadline)}.')
    maths.append(f'Target {inr(target)} − already set aside {inr(saved)} = {inr(remaining)} still to set aside.')
    base.update(target_paise=target, remaining_paise=remaining, months_left=months, maths=maths)

    if remaining == 0:
        base.update(required_monthly_paise=0)
        return {**base, 'status': ON_TRACK, 'status_label': STATUS_LABEL[ON_TRACK], 'reason': 'target_set_aside',
                'note': 'The amount already set aside covers the target amount, so nothing more is needed '
                        'each month for this goal.'}, 0
    if months == 0:
        return {**base, 'status': DATE_PASSED, 'status_label': STATUS_LABEL[DATE_PASSED], 'reason': None,
                'note': f'The target date has passed with {inr(remaining)} still to set aside. '
                        'Choose a new target date to see a monthly amount.'}, 0

    required = _up(-(-remaining // months))
    maths.append(f'{months} {"month" if months == 1 else "months"} left until {_day(deadline)}.')
    maths.append(f'{inr(remaining)} ÷ {months} = {inr(required)} a month (rounded up to whole rupees).')
    maths.append('No investment growth is assumed (0% return), so this is the plain amount to set aside each month.')
    base.update(required_monthly_paise=required)

    if room_left is None:
        return {**_missing(base, 'monthly_room_unknown',
                           f'This goal needs {inr(required)} a month, but Advisor has not checked your safe-to-invest '
                           f'amount yet, so it cannot say whether that fits. {room_next_step}'),
                'next_step': room_next_step}, 0

    share = min(room_left, required)
    base.update(room_for_goal_paise=room_left)
    if share == required:
        maths.append(f'Safe-to-invest amount left for this goal: {inr(room_left)} a month. '
                     f'{inr(required)} fits within it.')
        return {**base, 'status': ON_TRACK, 'status_label': STATUS_LABEL[ON_TRACK], 'reason': None,
                'note': f'Setting aside {inr(required)} every month until {_day(deadline)} would cover the amount '
                        'still needed, with no growth assumed. This is an estimate, not a promise: income, costs '
                        'and prices can change.'}, share
    more = required - share
    maths.append(f'Safe-to-invest amount left for this goal: {inr(room_left)} a month. '
                 f'{inr(required)} − {inr(share)} = {inr(more)} a month gap.')
    base['more_needed_monthly_paise'] = more
    return {**base, 'status': NEEDS_MORE, 'status_label': STATUS_LABEL[NEEDS_MORE], 'reason': None,
            'note': f'This goal needs {inr(required)} a month, and {inr(share)} a month of your checked '
                    f'safe-to-invest amount is left for it: a gap of {inr(more)} a month. Ways to close the gap: '
                    'a later target date, a lower target amount, or more room each month if your income or '
                    'expenses change.'}, share


def _notes(result, room_reason, gap, reserve, shortfall):
    notes = []
    goals = result['goals']
    if not goals:
        return notes
    room = result['monthly_room_paise']
    if shortfall and shortfall > 0:
        notes.append(f'Your expenses are above your income by {inr(_up(shortfall))} a month, so there is no '
                     'safe-to-invest amount for goals right now. Closing that gap comes first.')
    elif room is None:
        notes.append("Advisor has not checked your safe-to-invest amount yet"
                     + (f': {room_reason.rstrip(".")}.' if room_reason else '.'))
    else:
        notes.append(f"Safe to invest is the {inr(room)} a month that Advisor's checks leave after everyday "
                     'expenses, EMIs, the emergency-fund top-up and a 10% safety buffer.')
    if room is not None and len(goals) > 1:
        notes.append('Goals share the safe-to-invest amount in priority order, priority 1 first: each goal '
                     'counts only what higher-priority goals have not already used.')
    combined = result['combined_required_monthly_paise']
    if room is not None and combined:
        over = result['combined_gap_monthly_paise']
        notes.append(f'All your goals together need {inr(combined)} a month, against {inr(room)} a month '
                     'safe to invest' + (f': a gap of {inr(over)} a month.' if over else '.'))
    if gap is not None and gap > 0:
        top_up = (f' The safe-to-invest amount is what is left after the {inr(_up(reserve))} a month '
                  'emergency top-up, so saving for goals competes with building it.'
                  if reserve else ' Building it comes before saving for goals.')
        notes.append(f'Emergency fund first: it is {inr(_up(gap))} short of six months of expenses.' + top_up)
    if room:
        notes.append('If part of the safe-to-invest amount already goes into SIPs or other savings, less is '
                     'left for goals.')
    notes.append('No investment growth is assumed (0% return). This is an educational estimate, not a promise.')
    return notes


def summary_line(result):
    """One short deterministic line, or None when there are no goals."""
    goals = result.get('goals') or []
    if not goals:
        return None
    counts = result.get('counts') or {}
    parts = []
    if counts.get(ON_TRACK):
        parts.append(f'{counts[ON_TRACK]} on track')
    short = [g for g in goals if g['status'] == NEEDS_MORE]
    if short:
        total = sum(g['more_needed_monthly_paise'] for g in short)
        parts.append(f'{len(short)} {"needs" if len(short) == 1 else "need"} {inr(total)} more a month in total')
    if counts.get(DATE_PASSED):
        parts.append(f'{counts[DATE_PASSED]} past the target date')
    if counts.get(MISSING_DETAILS):
        parts.append(f'{counts[MISSING_DETAILS]} with missing details')
    n = len(goals)
    return f'{n} {"goal" if n == 1 else "goals"}: ' + ', '.join(parts) + '.'
