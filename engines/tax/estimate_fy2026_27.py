"""Educational old vs new regime estimate for FY 2026-27 (AY 2027-28). Pilot preview only.

Pure integer-paise arithmetic, no I/O and no filing. It is an estimate for a resident individual
with salary and other income taxed at normal slab rates, total income up to INR 50 lakh (so no
surcharge). It is NOT tax advice, NOT a tax return and NOT reviewed by a tax professional.

Rule source: Budget 2025 (Finance Act 2025) figures for individuals, which Budget 2026 kept for
FY 2026-27 (BusinessToday, 1 Feb 2026 and 1 Apr 2026). The Income-tax Act, 2025 applies from
1 April 2026 and renumbers sections; the familiar old section names (80C, 80D, 87A) are used as
labels only. Independent review is still pending; see docs/pilot/before-public-launch.md.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

RULE_VERSION = 'pilot-fy2026-27-v1'
FINANCIAL_YEAR = '2026-27'
ASSESSMENT_YEAR = '2027-28'
LABEL = ('Educational estimate for FY 2026-27 (AY 2027-28). Not tax advice and not a tax return. '
         'Check with a chartered accountant or the Income Tax Department before you decide.')

LAKH = 100_000 * 100  # paise
RUPEE = 100

NEW = dict(
    standard_deduction=75_000 * RUPEE,
    slabs=[(4 * LAKH, 0), (8 * LAKH, 500), (12 * LAKH, 1000), (16 * LAKH, 1500),
           (20 * LAKH, 2000), (24 * LAKH, 2500), (None, 3000)],
    rebate_limit=12 * LAKH, rebate_cap=60_000 * RUPEE, marginal_relief=True,
)
OLD = dict(
    standard_deduction=50_000 * RUPEE,
    slabs={'adult': [(int(2.5 * LAKH), 0), (5 * LAKH, 500), (10 * LAKH, 2000), (None, 3000)],
           'senior': [(3 * LAKH, 0), (5 * LAKH, 500), (10 * LAKH, 2000), (None, 3000)],
           'super_senior': [(5 * LAKH, 0), (10 * LAKH, 2000), (None, 3000)]},
    rebate_limit=5 * LAKH, rebate_cap=12_500 * RUPEE, marginal_relief=False,
)
CAPS = {
    'section_80c': int(1.5 * LAKH),
    'nps_80ccd1b': 50_000 * RUPEE,
    'health_self': 25_000 * RUPEE, 'health_self_senior': 50_000 * RUPEE,
    'health_parents': 25_000 * RUPEE, 'health_parents_senior': 50_000 * RUPEE,
    'home_loan_interest': 2 * LAKH,
}
CESS_BPS = 400
INCOME_CEILING = 50 * LAKH

ASSUMPTIONS = [
    'Resident individual. Salary and other income are taxed at normal slab rates.',
    'Not included: capital gains, business income, rent from let-out property, employer NPS, '
    'savings interest deductions (80TTA/80TTB), education loan interest and other special cases.',
    'HRA exemption is the amount you entered; it is not worked out here.',
    'Home loan interest is for a house you live in, capped at ₹2,00,000 in the old regime.',
    'Old regime caps: 80C ₹1,50,000; NPS 80CCD(1B) ₹50,000; health insurance ₹25,000 for you '
    '(₹50,000 if 60 or older) and ₹25,000 for parents (₹50,000 if a parent is 60 or older).',
    'Rebate: new regime up to ₹60,000 when taxable income is up to ₹12,00,000 (with marginal relief '
    'just above it); old regime up to ₹12,500 when taxable income is up to ₹5,00,000.',
    'Health and education cess 4%. Taxable income and tax are rounded to the nearest ₹10.',
    'Section names are the familiar ones from the 1961 Act. The Income-tax Act, 2025 applies from '
    '1 April 2026 and uses new section numbers for the same items.',
]

DEDUCTION_LABEL = {
    'section_80c': '80C (EPF, PPF, ELSS, life insurance, home loan principal, tuition fees)',
    'nps_80ccd1b': 'Extra NPS contribution, 80CCD(1B)',
    'health_self': 'Health insurance for you and family, 80D',
    'health_parents': 'Health insurance for parents, 80D',
}


def round_ten(paise: int) -> int:
    """Drop paise, then round rupees to the nearest ten, ties upward (ss.288A/288B style)."""
    if paise < 0:
        raise ValueError('round non-negative amounts only')
    return ((paise // RUPEE + 5) // 10) * 10 * RUPEE


def _band(age: int) -> str:
    return 'super_senior' if age >= 80 else 'senior' if age >= 60 else 'adult'


def slab_tax(taxable: int, slabs) -> int:
    lower, total = 0, 0
    for upper, rate in slabs:
        top = taxable if upper is None else min(taxable, upper)
        if top > lower:
            total += (top - lower) * rate
        if upper is None or taxable <= upper:
            break
        lower = upper
    return total // 10000


def _regime_tax(taxable: int, rule: dict, slabs) -> Dict[str, int]:
    base = slab_tax(taxable, slabs)
    rebate = 0
    if taxable <= rule['rebate_limit']:
        rebate = min(base, rule['rebate_cap'])
    elif rule['marginal_relief']:
        rebate = max(0, base - (taxable - rule['rebate_limit']))
    after = base - rebate
    cess = after * CESS_BPS // 10000
    return {'tax_before_rebate_paise': base, 'rebate_paise': rebate, 'cess_paise': cess,
            'total_tax_paise': round_ten(after + cess)}


def old_deductions(inputs: Dict[str, Any], extra: Optional[Dict[str, int]] = None) -> Dict[str, int]:
    """Old regime deductions after caps. ``extra`` adds amounts on top of what was entered."""
    extra = extra or {}
    age = inputs['age']
    get = lambda key: inputs.get(key + '_paise', 0) + extra.get(key, 0)  # noqa: E731
    salary = inputs['annual_salary_paise']
    return {
        'standard_deduction': min(salary, OLD['standard_deduction']),
        'hra_exemption': min(inputs.get('hra_exemption_paise', 0), salary),
        'home_loan_interest': min(inputs.get('home_loan_interest_paise', 0), CAPS['home_loan_interest']),
        'section_80c': min(get('section_80c'), CAPS['section_80c']),
        'nps_80ccd1b': min(get('nps_80ccd1b'), CAPS['nps_80ccd1b']),
        'health_self': min(get('health_self'), CAPS['health_self_senior' if age >= 60 else 'health_self']),
        'health_parents': min(get('health_parents'),
                              CAPS['health_parents_senior' if inputs.get('parents_senior') else 'health_parents']),
    }


def _gross(inputs: Dict[str, Any]) -> int:
    return inputs['annual_salary_paise'] + inputs.get('other_income_paise', 0)


def old_regime(inputs: Dict[str, Any], extra: Optional[Dict[str, int]] = None,
               flat_extra: int = 0) -> Dict[str, Any]:
    gross = _gross(inputs)
    deductions = old_deductions(inputs, extra)
    allowed = min(gross, sum(deductions.values()) + flat_extra)
    taxable = round_ten(gross - allowed)
    return {'regime': 'old', 'gross_income_paise': gross, 'deductions_paise': deductions,
            'total_deductions_paise': allowed, 'taxable_income_paise': taxable,
            **_regime_tax(taxable, OLD, OLD['slabs'][_band(inputs['age'])])}


def new_regime(inputs: Dict[str, Any]) -> Dict[str, Any]:
    gross = _gross(inputs)
    deductions = {'standard_deduction': min(inputs['annual_salary_paise'], NEW['standard_deduction'])}
    allowed = min(gross, deductions['standard_deduction'])
    taxable = round_ten(gross - allowed)
    return {'regime': 'new', 'gross_income_paise': gross, 'deductions_paise': deductions,
            'total_deductions_paise': allowed, 'taxable_income_paise': taxable,
            **_regime_tax(taxable, NEW, NEW['slabs'])}


def _room(inputs: Dict[str, Any]) -> Dict[str, int]:
    """Unused old-regime room per deduction, given what was entered."""
    used = old_deductions(inputs)
    caps = {
        'section_80c': CAPS['section_80c'], 'nps_80ccd1b': CAPS['nps_80ccd1b'],
        'health_self': CAPS['health_self_senior' if inputs['age'] >= 60 else 'health_self'],
        'health_parents': CAPS['health_parents_senior' if inputs.get('parents_senior') else 'health_parents'],
    }
    return {key: max(0, cap - used[key]) for key, cap in caps.items()}


def break_even_extra(inputs: Dict[str, Any], target: int) -> Optional[int]:
    """Smallest extra old-regime deduction (whole rupees) that brings old tax to or below ``target``."""
    limit = _gross(inputs)
    if old_regime(inputs, flat_extra=limit)['total_tax_paise'] > target:
        return None
    lo, hi = 0, limit // RUPEE
    while lo < hi:
        mid = (lo + hi) // 2
        if old_regime(inputs, flat_extra=mid * RUPEE)['total_tax_paise'] <= target:
            hi = mid
        else:
            lo = mid + 1
    return lo * RUPEE


def _rs(paise: int) -> str:
    rupees = paise // RUPEE
    digits = str(rupees)
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    return '₹' + ','.join(groups)


def estimate(inputs: Dict[str, Any], *, can_invest: Optional[bool] = None) -> Dict[str, Any]:
    """Compare both regimes and list plain-language suggestions.

    ``can_invest`` is the app's own cash-flow verdict (False = nothing left to invest each month);
    when False, suggestions that mean putting money in carry a warning instead of a push.
    """
    envelope = {'rule_version': RULE_VERSION, 'financial_year': FINANCIAL_YEAR,
                'assessment_year': ASSESSMENT_YEAR, 'label': LABEL, 'assumptions': ASSUMPTIONS,
                'educational_only': True, 'filing_enabled': False, 'tax_advice': False}
    reasons = []
    if inputs['age'] < 18:
        reasons.append('This estimate is for adults only.')
    if _gross(inputs) > INCOME_CEILING:
        reasons.append('Income above ₹50,00,000 needs surcharge rules this estimate does not cover.')
    if reasons:
        return {**envelope, 'status': 'outside_scope', 'reasons': reasons, 'old': None, 'new': None,
                'suggestions': []}

    old, new = old_regime(inputs), new_regime(inputs)
    diff = old['total_tax_paise'] - new['total_tax_paise']
    lower = 'new' if diff > 0 else 'old' if diff < 0 else 'same'
    suggestions: List[Dict[str, Any]] = []

    if lower == 'same':
        suggestions.append({'id': 'regime', 'title': f"Both regimes come to about {_rs(new['total_tax_paise'])}",
                            'detail': 'The new regime is the default and needs no proofs of investment.'})
    else:
        name = 'New' if lower == 'new' else 'Old'
        suggestions.append({'id': 'regime', 'saving_paise': abs(diff),
            'title': f'{name} regime looks lower by about {_rs(abs(diff))} a year',
            'detail': (f"Estimated tax: new regime {_rs(new['total_tax_paise'])}, old regime "
                       f"{_rs(old['total_tax_paise'])}. Salaried people can pick the regime each year "
                       'when filing. Tell your employer at the start of the year so the right tax is cut '
                       'from your salary.')})

    room = _room(inputs)
    total_room = sum(room.values())
    # When even every deduction used in full leaves the old regime dearer, say so on each room line.
    new_stays_lower = bool(total_room) and old_regime(inputs, extra=room)['total_tax_paise'] > new['total_tax_paise']
    for key, amount in room.items():
        if not amount:
            continue
        with_room = old_regime(inputs, extra={key: amount})
        saving = old['total_tax_paise'] - with_room['total_tax_paise']
        if saving <= 0:
            continue
        suggestions.append({'id': 'room_' + key, 'saving_paise': saving, 'room_paise': amount,
            'title': f'{_rs(amount)} of room left in {DEDUCTION_LABEL[key]}',
            'detail': (f'Using it would lower old-regime tax by about {_rs(saving)}. This only helps if you '
                       'choose the old regime.' + (' With your figures the new regime stays lower even then, so '
                       'this is not a reason to invest more.' if new_stays_lower else ''))})
    if can_invest is False and any(item['id'].startswith('room_') for item in suggestions):
        suggestions.append({'id': 'cash_first', 'title': 'Cover your monthly costs first',
            'detail': ('Your last analysis found no money left to invest each month. Cover expenses and your '
                       'emergency fund before putting money in only to save tax.')})

    if total_room:
        full = old_regime(inputs, extra=room)
        gap = full['total_tax_paise'] - new['total_tax_paise']
        if gap > 0:
            detail = (f"Even with every listed deduction used in full, the old regime would be about {_rs(full['total_tax_paise'])}, "
                      f"still {_rs(gap)} more than the new regime. Investing only to save tax would not pay off here.")
        elif gap < 0 and lower != 'old':
            detail = (f"With every listed deduction used in full, the old regime would be about {_rs(full['total_tax_paise'])}, "
                      f"{_rs(-gap)} less than the new regime.")
        else:
            detail = ''
        if detail:
            suggestions.append({'id': 'all_room', 'title': 'If you used all the room', 'detail': detail})

    if lower == 'new' and diff > 0:
        extra = break_even_extra(inputs, new['total_tax_paise'])
        if extra is not None:
            suggestions.append({'id': 'break_even', 'break_even_extra_paise': extra,
                'title': f'The old regime catches up at about {_rs(-(-extra // (1000 * RUPEE)) * 1000 * RUPEE)} more in deductions',
                'detail': ('That is the extra deduction (beyond what you entered) at which the old regime '
                           'stops costing more.' + (' It is more than the room listed above.' if extra > total_room else ''))})

    if lower == 'new' and (inputs.get('hra_exemption_paise') or inputs.get('home_loan_interest_paise')):
        suggestions.append({'id': 'new_regime_exclusions', 'title': 'HRA and home loan interest do not count in the new regime',
                            'detail': 'They lower tax only in the old regime, and they are already in the old-regime figure above.'})

    return {**envelope, 'status': 'estimate', 'reasons': [], 'old': old, 'new': new,
            'lower_regime': lower, 'difference_old_minus_new_paise': diff,
            'unused_room_paise': room, 'suggestions': suggestions}
