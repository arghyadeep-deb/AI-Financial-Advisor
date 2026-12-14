"""Current value of each declared holding, for the Portfolio page. Educational, not advice.

On only while ``config.pilot_preview_active``, like the tax suggestions; otherwise the endpoints
answer 404 and the Portfolio page looks exactly as before.

Price basis, in order:
1. Mutual funds: the latest NAV from AMFI's public NAV file (only while ``config.amfi_nav_active``),
   matched by ISIN first (the holding's fund code or its instrument id), then by AMFI scheme code
   (the holding's fund code), then by exact scheme name (the instrument id, ignoring case and
   repeated spaces). A bare number in the instrument id is never taken as a scheme code, because
   exchange stock codes are numbers too.
2. Otherwise the owner's own dated price on the holding ("Your price on <date>"). An AMFI NAV more
   than ``STALE_NAV_DAYS`` old is still shown, marked as old, unless the owner's price is newer.
3. Otherwise no value ("No current price yet"). A missing price is never invented or counted as zero.

Stock prices: no free, key-less, permitted live source is used, so stocks use the owner's price.

This is a read-only view next to the existing valuation; it never changes the stored book or
the established ``/portfolio/valuation`` response.
"""
from datetime import date
from fractions import Fraction

from fastapi import HTTPException

from backend.core.config import config
from backend.integrations.market_data.amfi import ISIN, AmfiNavCache, name_key, normalise_fund_code
from backend.schemas.portfolio import FundCodeWrite, HoldingsWrite
from backend.services import portfolio_service

NOTICE = ('Educational estimate of what your declared holdings are worth at the latest price we have. '
          'Not investment advice, and not a recommendation to buy, sell or hold.')
NO_PRICE = 'No current price yet'
GAIN_SCOPE = 'On holdings with a recorded cost'
# A NAV older than this many days (a fund that stopped publishing, or a file AMFI has not updated)
# is marked as old, and the owner's own price wins if it is newer.
STALE_NAV_DAYS = 7

_cache: AmfiNavCache | None = None


def capability():
    """disabled | enabled, answered with 200 so a page can check before it asks for values
    (the values route itself answers 404 while the pilot preview is off)."""
    if not config.pilot_preview_active:
        return {'feature': 'current_values', 'state': 'disabled',
                'notice': 'Current values are not available in this build.'}
    return {'feature': 'current_values', 'state': 'enabled'}


def enabled():
    if not config.pilot_preview_active:
        raise HTTPException(404, 'Resource not found.')


def check_fund_codes_allowed(payload: HoldingsWrite):
    """Fund codes are part of the pilot preview. With it off, a book that sets one is refused exactly
    like any other unknown field was before (422), so the stored shape stays as it was."""
    if config.pilot_preview_active:
        return
    if any(o.fund_code is not None for o in payload.data.observations):
        raise HTTPException(422, 'Fund codes are not available in this build.')


def nav_cache() -> AmfiNavCache:
    global _cache
    if _cache is None:
        _cache = AmfiNavCache(refresh_seconds=config.AMFI_NAV_REFRESH_HOURS * 3600)
    return _cache


def day_text(day: date) -> str:
    """12 Dec 2026"""
    return f'{day.day} {day:%b %Y}'


def _rounded(value: Fraction) -> int:
    """Half-even to whole paise, the same rule as the valuation engine."""
    quotient, remainder = divmod(value.numerator, value.denominator)
    if remainder * 2 > value.denominator or (remainder * 2 == value.denominator and quotient % 2):
        quotient += 1
    return quotient


def match(observation: dict, index: dict):
    """(quote, how) for a holding: ISIN, then scheme code, then exact scheme name; (None, None) if none."""
    code = normalise_fund_code(observation.get('fund_code') or '')
    instrument = (observation.get('instrument_id') or '').strip().upper()
    for isin in (code, instrument):
        if isin and ISIN.match(isin) and isin in index:
            return index[isin], 'isin'
    if code and code.isdigit() and code in index:
        return index[code], 'scheme_code'
    by_name = index.get(name_key(observation.get('instrument_id') or ''))
    return (by_name, 'scheme_name') if by_name is not None else (None, None)


def _gain(value_paise, cost_paise):
    # No current value, or no recorded cost (a cost of zero records none): no gain is shown.
    if value_paise is None or not cost_paise:
        return None, None
    gain = value_paise - cost_paise
    return gain, _rounded(Fraction(gain * 10000, cost_paise))


def _row(obs: dict, index: dict, today: date) -> dict:
    units = Fraction(obs['units'])
    row = {'account_ref': obs['account_ref'], 'instrument_id': obs['instrument_id'], 'units': obs['units'],
           'asset_class': obs.get('asset_class'), 'fund_code': obs.get('fund_code'),
           'cost_basis_paise': obs.get('cost_basis_paise'), 'basis': 'none', 'match': None,
           'stale': False, 'exact_value': None}
    quote, how = match(obs, index)
    if quote is not None and quote.nav_date > today:
        quote, how = None, None          # a NAV dated after today is not used
    own_date = date.fromisoformat(obs['price_date']) if obs.get('price_date') else None
    own_ok = obs.get('price_paise') is not None and own_date is not None and own_date <= today
    stale = quote is not None and (today - quote.nav_date).days > STALE_NAV_DAYS
    if quote is not None and not (stale and own_ok and own_date > quote.nav_date):
        row.update(basis='amfi_nav', match=how, nav=f'{quote.nav:.4f}', price_date=quote.nav_date.isoformat(),
                   scheme_code=quote.scheme_code, scheme_name=quote.scheme_name, stale=stale,
                   label=f'AMFI NAV on {day_text(quote.nav_date)}' + (' (more than a week old)' if stale else ''),
                   exact_value=units * Fraction(quote.nav) * 100)
    elif own_ok:
        row.update(basis='owner_price', price_paise=obs['price_paise'], price_date=own_date.isoformat(),
                   label=f'Your price on {day_text(own_date)}', exact_value=units * obs['price_paise'])
    else:
        row['label'] = NO_PRICE
    row['value_paise'] = None if row['exact_value'] is None else _rounded(row['exact_value'])
    row['gain_paise'], row['gain_bps'] = _gain(row['value_paise'], row['cost_basis_paise'])
    # The NAV file was read but has no scheme with the owner's fund code: say so, so they can fix it.
    code = normalise_fund_code(obs.get('fund_code') or '')
    row['fund_code_not_found'] = bool(code and index) and code not in index
    return row


def current_values(db, owner, today: date | None = None):
    enabled()
    day = today or portfolio_service.today()
    try:
        book = portfolio_service.get(db, owner, 'holdings')
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        return {'status': 'no_holdings', 'holdings': [], 'notice': NOTICE, 'nav_source': _source_off()}
    observations = [o for o in book.data['observations'] if not o.get('closed')]
    if config.amfi_nav_active and observations:
        index, fetched_at, state = nav_cache().index()
        source = {'state': state, 'name': 'AMFI', 'fetched_at': fetched_at.isoformat() if fetched_at else None}
    else:
        index, source = {}, _source_off()
    rows = [_row(o, index, day) for o in observations]
    priced = [r for r in rows if r['exact_value'] is not None]
    known = _rounded(sum((r['exact_value'] for r in priced), Fraction(0)))
    complete = len(priced) == len(rows)
    # The overall gain and % cover only holdings with both a current value and a recorded cost. A cost of
    # zero is no recorded cost: counting that holding's whole value as gain made the % look huge.
    with_cost = [r for r in priced if r['cost_basis_paise']]
    cost = sum(r['cost_basis_paise'] for r in with_cost)
    gain_value = _rounded(sum((r['exact_value'] for r in with_cost), Fraction(0))) if with_cost else None
    gain, gain_bps = _gain(gain_value, cost if with_cost else None)
    for r in rows:
        r.pop('exact_value')
    return {'status': 'complete' if complete else ('partial' if priced else 'unavailable'),
            'holdings_revision': book.revision, 'as_of': day.isoformat(),
            'total_value_paise': known if complete and rows else None,
            'known_value_paise': known if priced else None, 'priced_holdings': len(priced),
            'total_holdings': len(rows),
            'gain_paise': gain, 'gain_bps': gain_bps, 'gain_cost_paise': cost if with_cost else None,
            'gain_holdings': len(with_cost), 'gain_scope': GAIN_SCOPE, 'holdings': rows, 'nav_source': source,
            'stock_prices': 'owner_price_only', 'notice': NOTICE}


def _source_off():
    return {'state': 'off', 'name': 'AMFI', 'fetched_at': None}


def set_fund_code(db, owner, payload: FundCodeWrite):
    """Write a new holdings revision with this holding's fund code set (or cleared). Nothing else changes."""
    enabled()
    code = None
    if payload.fund_code and payload.fund_code.strip():
        code = normalise_fund_code(payload.fund_code)
        if code is None:
            raise HTTPException(422, 'Enter an AMFI scheme code (digits) or a 12-character ISIN.')
    latest = portfolio_service.get(db, owner, 'holdings')
    data = {k: v for k, v in latest.data.items()}
    observations, found = [], False
    for obs in data['observations']:
        obs = dict(obs)
        if obs['account_ref'] == payload.account_ref and obs['instrument_id'] == payload.instrument_id:
            found = True
            obs.pop('fund_code', None)
            if code:
                obs['fund_code'] = code
        observations.append(obs)
    if not found:
        raise HTTPException(404, 'Portfolio resource not found.')
    write = HoldingsWrite(expected_revision=payload.expected_revision, idempotency_key=payload.idempotency_key,
                          reason=payload.reason, data={**data, 'confirmed': True, 'observations': observations})
    return portfolio_service.write(db, owner, 'holdings', write)
