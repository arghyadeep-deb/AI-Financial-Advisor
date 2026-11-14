"""Bounded hypothetical calculations; Decimal values are unrounded paise.

Annual end-of-period cash flows only. These are assumption scenarios, never
market prices, price targets, expected returns or personal recommendations.
"""
from decimal import Decimal, localcontext


def _rate(value):
    if not isinstance(value, Decimal) or not value.is_finite() or not Decimal(0) <= value <= Decimal(10):
        raise ValueError('finite decimal annual rate in [0, 10] required')


def _money(value):
    if type(value) is not int or abs(value) > 10**18:
        raise ValueError('bounded integer paise required')


def ratio(numerator: int | None, denominator: int | None):
    if numerator is None or denominator is None:
        return None
    _money(numerator)
    _money(denominator)
    if denominator == 0:
        return None
    with localcontext() as context:
        context.prec = 50
        return Decimal(numerator) / Decimal(denominator)


def discounted_cashflows(cashflows: tuple[int, ...] | None, discount: Decimal):
    _rate(discount)
    if cashflows is None or not cashflows:
        return {'status': 'unavailable', 'value_paise_unrounded': None, 'kind': 'assumption_scenario'}
    if not isinstance(cashflows, tuple) or len(cashflows) > 100:
        raise ValueError('at most 100 annual cash flows required')
    for value in cashflows:
        _money(value)
    with localcontext() as context:
        context.prec = 50
        total = sum((Decimal(c) / (1 + discount) ** t for t, c in enumerate(cashflows, 1)), Decimal(0))
    return {'status': 'complete', 'kind': 'assumption_scenario',
            'value_paise_unrounded': total, 'discount': discount,
            'cashflows_paise': cashflows, 'timing': 'annual_end_of_period',
            'rule_version': 'research.v2', 'terminal_value': None,
            'limitation': 'Assumed cash flows; no terminal value or target price'}


def bond_scenario(face_paise: int | None, coupon_paise: int | None,
                  years: int | None, yield_rate: Decimal):
    _rate(yield_rate)
    if face_paise is None or coupon_paise is None or years is None:
        return {'status': 'unavailable', 'value_paise_unrounded': None, 'kind': 'assumption_scenario'}
    _money(face_paise)
    _money(coupon_paise)
    if face_paise <= 0 or coupon_paise < 0 or type(years) is not int or not 1 <= years <= 100:
        raise ValueError('positive face, nonnegative annual coupon and years 1..100 required')
    result = discounted_cashflows((coupon_paise,) * (years - 1) + (coupon_paise + face_paise,), yield_rate)
    return dict(result, face_paise=face_paise, coupon_paise=coupon_paise, years=years,
                limitation='Annual coupon assumption; no accrued interest, default, tax or price prediction')
