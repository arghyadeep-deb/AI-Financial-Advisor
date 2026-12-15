"""Current values: AMFI NAV for funds, the owner's dated price otherwise, never an invented price.

No test downloads anything: the NAV cache reads a small made-up NAVAll.txt fixture, and the real
download function is replaced by one that records any call (each test then checks there was none).
Expected figures are worked by hand in the comments.
"""
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from backend.core.config import config
from backend.integrations.market_data import amfi
from backend.integrations.market_data.amfi import AmfiNavCache, name_key, normalise_fund_code, parse_nav_all
from backend.schemas.portfolio import HoldingsWrite
from backend.services import current_values_service, portfolio_service
from tests.api.test_tenancy import signup

FIXTURE = (Path(__file__).parent / 'fixtures' / 'NAVAll_sample.txt').read_text()
DAY = date(2026, 12, 13)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(portfolio_service, 'today', lambda: DAY)
    calls = []

    def no_network(*args, **kwargs):
        calls.append(args)
        raise AssertionError('tests must not download the NAV file')
    monkeypatch.setattr(amfi, 'download', no_network)
    monkeypatch.setattr(current_values_service, '_cache', None)
    yield calls
    assert calls == [], 'a test tried to download the NAV file'


def preview_on(monkeypatch, *, nav=True, text=FIXTURE):
    """Pilot preview on (invite-only sign-up with an invite list). Call after signing people up."""
    monkeypatch.setattr(config, 'AMFI_NAV_ENABLED', nav)
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', True)
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', True)
    monkeypatch.setattr(config, 'SIGNUP_ALLOWED_EMAILS', frozenset({'owner@example.com'}))
    fetches = []

    def fetch():
        fetches.append(1)
        return text
    monkeypatch.setattr(current_values_service, '_cache', AmfiNavCache(fetcher=fetch))
    return fetches


def obs(instrument, units, **extra):
    return {'account_ref': 'folio-1', 'instrument_id': instrument, 'units': units,
            'observation_date': DAY.isoformat(), **extra}


def save(client, headers, observations, revision=0):
    body = HoldingsWrite(expected_revision=revision, idempotency_key=uuid4().hex, reason='Owner reviewed',
                         data={'confirmed': True, 'source': 'manual', 'as_of': DAY.isoformat(),
                               'inventory_complete': True, 'observations': observations})
    response = client.post('/portfolio/holdings', headers=headers, json=body.model_dump(mode='json'))
    assert response.status_code == 200, response.text
    return response.json()


def values(client, headers):
    response = client.get('/portfolio/current-values', headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    return body, {r['instrument_id']: r for r in body['holdings']}


BOOK = [
    # Fund code is an AMFI scheme code (digits): scheme-code match.
    obs('Example Large Cap', '10.5', fund_code='900001', cost_basis_paise=100000, asset_class='equity'),
    # Instrument id is itself a fund ISIN (the scheme's reinvestment ISIN): ISIN match.
    obs('INF000Y01015', '2'),
    # Instrument id is the exact scheme name, in another case and spacing: name match.
    obs('SAMPLE  FLEXI CAP FUND - Direct Plan - Growth', '4', cost_basis_paise=30000),
    # A stock with only the owner's own dated price.
    obs('synthetic-stock', '3', price_paise=40000, price_date='2026-12-10', cost_basis_paise=100000),
    # A fund code that is not in the file, and no price of the owner's: nothing to show.
    obs('Unknown Fund', '1', fund_code='900099'),
]


# ---------- parser ----------

def test_parser_reads_data_lines_only_and_skips_missing_nav():
    index = parse_nav_all(FIXTURE)
    codes = {k for k in index if not k.startswith('name:')}
    assert codes == {'900001', 'INF000X01011', '900002', 'INF000X01029', 'INF000X01037', '900003', 'INF000Y01015',
                     '900005', 'INF000Z01019', '900006', 'INF000Z01027', '900007', 'INF000Z01035',
                     '900008', 'INF000Z01043'}
    quote = index['INF000X01011']
    assert quote is index['900001'] is index[name_key('Example Large Cap Fund - Direct Plan - Growth')]
    assert quote.nav == Decimal('123.4567') and quote.nav_date == date(2026, 12, 12)
    assert quote.scheme_name == 'Example Large Cap Fund - Direct Plan - Growth'
    assert index['INF000X01037'].isins == ('INF000X01029', 'INF000X01037')
    # 'N.A.' is not a price, so scheme 900004 and its ISIN and name are absent rather than zero.
    assert '900004' not in index and 'INF000Y01023' not in index
    assert name_key('Sample Paused Fund - Growth') not in index
    # Two scheme codes share one name: no name key, so a name never picks one of them at random.
    assert name_key('Twin Name Fund - Growth') not in index


def test_parser_ignores_garbage():
    assert parse_nav_all('') == {}
    assert parse_nav_all('<html>blocked</html>\n1;x;y;Fund;-5;01-Jan-2026\n2;-;-;Fund;7;2026-01-01\n'
                         '3;-;-;Fund;N.A.;01-Jan-2026\n4;-;-;;9;01-Jan-2026') == {}


def test_parser_accepts_windows_line_endings():
    index = parse_nav_all(FIXTURE.replace('\n', '\r\n'))
    assert index['900001'].nav == Decimal('123.4567')


@pytest.mark.parametrize('given,expected', [
    (' inf000x01011 ', 'INF000X01011'), ('0900001', '900001'), ('900001', '900001'),
    ('INE000A01010', 'INE000A01010'), ('ABC', None), ('', None), ('INF000X0101', None), ('12345678', None)])
def test_fund_code_normalisation(given, expected):
    assert normalise_fund_code(given) == expected


# ---------- matching ----------

def test_matching_order_isin_then_scheme_code_then_name():
    index = parse_nav_all(FIXTURE)
    match = current_values_service.match
    # An ISIN fund code beats the name.
    quote, how = match(obs('Sample Flexi Cap Fund - Direct Plan - Growth', '1', fund_code='INF000X01011'), index)
    assert (quote.scheme_code, how) == ('900001', 'isin')
    # An ISIN instrument id beats a scheme code in the fund code.
    quote, how = match(obs('INF000Y01015', '1', fund_code='900001'), index)
    assert (quote.scheme_code, how) == ('900003', 'isin')
    # Scheme code beats the name.
    quote, how = match(obs('Sample Flexi Cap Fund - Direct Plan - Growth', '1', fund_code='900002'), index)
    assert (quote.scheme_code, how) == ('900002', 'scheme_code')
    # Name only, case and spacing ignored.
    quote, how = match(obs(' sample flexi cap fund -  direct plan - growth ', '1'), index)
    assert (quote.scheme_code, how) == ('900005', 'scheme_name')
    # A bare number as the instrument id is not a scheme code (it could be an exchange stock code).
    assert match(obs('900001', '1'), index) == (None, None)
    # A near name is not an exact name.
    assert match(obs('Sample Flexi Cap Fund', '1'), index) == (None, None)
    # A stock ISIN is simply not in the NAV file.
    assert match(obs('INE000A01010', '1'), index) == (None, None)


# ---------- cache ----------

def test_cache_refreshes_at_most_once_per_window_and_keeps_last_good_copy():
    now = [1000.0]
    calls = []
    answers = [FIXTURE, RuntimeError('timeout'), FIXTURE]

    def fetch():
        calls.append(now[0])
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    cache = AmfiNavCache(fetcher=fetch, refresh_seconds=3600, clock=lambda: now[0])
    index, fetched, state = cache.index()
    assert state == 'ok' and '900001' in index and fetched is not None
    now[0] += 3599
    assert cache.index()[2] == 'ok' and len(calls) == 1          # inside the window: no download
    now[0] += 1
    index, _, state = cache.index()                               # due: download fails
    assert len(calls) == 2 and state == 'stale' and '900001' in index
    now[0] += 60
    assert cache.index()[2] == 'stale' and len(calls) == 2       # waits 30 minutes after a failure
    now[0] += amfi.RETRY_AFTER_FAILURE_SECONDS
    assert cache.index()[2] == 'ok' and len(calls) == 3


def test_default_cache_ttl_is_twelve_hours():
    assert config.AMFI_NAV_REFRESH_HOURS == 12
    refresh = current_values_service.nav_cache()._refresh
    assert refresh == 12 * 3600
    now = [0.0]
    calls = []
    cache = AmfiNavCache(fetcher=lambda: calls.append(1) or FIXTURE, refresh_seconds=refresh, clock=lambda: now[0])
    cache.index()
    now[0] = 12 * 3600 - 1
    cache.index()
    assert len(calls) == 1
    now[0] = 12 * 3600
    cache.index()
    assert len(calls) == 2


def test_cache_with_no_good_copy_is_unavailable():
    def fail():
        raise OSError('blocked')
    cache = AmfiNavCache(fetcher=fail)
    assert cache.index() == ({}, None, 'unavailable')
    assert cache.lookup('900001') is None


def test_empty_or_garbled_file_counts_as_a_failure():
    cache = AmfiNavCache(fetcher=lambda: '<html>Service unavailable</html>')
    assert cache.index() == ({}, None, 'unavailable')


def test_download_refuses_hosts_other_than_amfi():
    assert amfi._amfi_url('https://www.amfiindia.com/spages/NAVAll.txt')
    assert amfi._amfi_url('https://portal.amfiindia.com/spages/NAVAll.txt')
    assert not amfi._amfi_url('http://www.amfiindia.com/spages/NAVAll.txt')
    assert not amfi._amfi_url('https://amfiindia.com.example.net/NAVAll.txt')
    assert not amfi._amfi_url('https://example.com/www.amfiindia.com')


def test_live_fetch_needs_both_switches_and_is_on_by_default_with_the_preview(monkeypatch):
    assert config.AMFI_NAV_ENABLED is True                      # default
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', False)
    assert not config.amfi_nav_active
    preview_on(monkeypatch)
    assert config.amfi_nav_active
    monkeypatch.setattr(config, 'AMFI_NAV_ENABLED', False)
    assert config.pilot_preview_active and not config.amfi_nav_active


# ---------- preview off: exactly as before ----------

def test_preview_off_hides_the_feature(client):
    owner = signup(client)
    assert not config.pilot_preview_active
    save(client, owner, [obs('synthetic-stock', '3', price_paise=40000, price_date='2026-12-10')])
    before = client.get('/portfolio/valuation', headers=owner)
    assert before.status_code == 200
    assert client.get('/portfolio/current-values', headers=owner).status_code == 404
    # The page asks this first, so a switched-off build makes no failing request (no console error).
    cap = client.get('/capabilities/current-values', headers=owner)
    assert cap.status_code == 200 and cap.json()['state'] == 'disabled'
    assert cap.headers['cache-control'] == 'no-store'
    response = client.post('/portfolio/holdings/fund-code', headers=owner, json={
        'expected_revision': 1, 'idempotency_key': uuid4().hex, 'reason': 'Owner set fund code',
        'account_ref': 'folio-1', 'instrument_id': 'synthetic-stock', 'fund_code': '900001'})
    assert response.status_code == 404
    # A fund code in a saved book is refused, as an unknown field was before this feature.
    body = HoldingsWrite(expected_revision=1, idempotency_key=uuid4().hex, reason='Owner reviewed',
                         data={'confirmed': True, 'source': 'manual', 'as_of': DAY.isoformat(), 'inventory_complete': True,
                               'observations': [obs('Example Large Cap', '1', fund_code='900001')]})
    assert client.post('/portfolio/holdings', headers=owner, json=body.model_dump(mode='json')).status_code == 422
    # The stored book keeps its earlier shape and the established valuation is untouched.
    stored = client.get('/portfolio/holdings', headers=owner).json()
    assert stored['revision'] == 1 and all('fund_code' not in o for o in stored['data']['observations'])
    assert client.get('/portfolio/valuation', headers=owner).json() == before.json()


# ---------- API ----------

def test_amfi_switched_off_uses_only_the_owners_price(client, monkeypatch):
    owner = signup(client)
    fetches = preview_on(monkeypatch, nav=False)
    save(client, owner, BOOK)
    body, rows = values(client, owner)
    assert body['nav_source']['state'] == 'off' and fetches == []
    for key in ('Example Large Cap', 'INF000Y01015', 'Unknown Fund'):
        assert rows[key]['basis'] == 'none' and rows[key]['value_paise'] is None
        assert rows[key]['label'] == 'No current price yet'
    stock = rows['synthetic-stock']
    # 3 units x Rs 400 = Rs 1,200 = 120000 paise; gain 120000 - 100000 = 20000 = 20.00% = 2000 bps.
    assert stock['basis'] == 'owner_price' and stock['label'] == 'Your price on 10 Dec 2026'
    assert (stock['value_paise'], stock['gain_paise'], stock['gain_bps']) == (120000, 20000, 2000)
    assert body['status'] == 'partial' and body['total_value_paise'] is None
    assert body['known_value_paise'] == 120000 and body['priced_holdings'] == 1 and body['total_holdings'] == 5
    assert 'not investment advice' in body['notice'].lower()


def test_amfi_nav_values_funds_and_falls_back_for_the_rest(client, monkeypatch):
    owner = signup(client)
    fetches = preview_on(monkeypatch)
    save(client, owner, BOOK)
    body, rows = values(client, owner)
    assert body['nav_source']['state'] == 'ok' and len(fetches) == 1

    fund = rows['Example Large Cap']
    # 10.5 x 123.4567 = 1,296.29535 rupees = 129629.535 paise -> 129630 (half-even).
    # Gain 129630 - 100000 = 29630 paise; 29630 / 100000 = 29.63% = 2963 bps.
    assert fund['basis'] == 'amfi_nav' and fund['match'] == 'scheme_code'
    assert fund['nav'] == '123.4567' and fund['price_date'] == '2026-12-12'
    assert fund['label'] == 'AMFI NAV on 12 Dec 2026' and fund['stale'] is False
    assert fund['scheme_name'] == 'Example Large Cap Fund - Direct Plan - Growth'
    assert (fund['value_paise'], fund['gain_paise'], fund['gain_bps']) == (129630, 29630, 2963)

    liquid = rows['INF000Y01015']
    # 2 x 2500.0001 = 5,000.0002 rupees = 500000.02 paise -> 500000. No cost basis, so no gain.
    assert liquid['basis'] == 'amfi_nav' and liquid['match'] == 'isin' and liquid['scheme_code'] == '900003'
    assert liquid['label'] == 'AMFI NAV on 11 Dec 2026'
    assert (liquid['value_paise'], liquid['gain_paise'], liquid['gain_bps']) == (500000, None, None)

    flexi = rows['SAMPLE  FLEXI CAP FUND - Direct Plan - Growth']
    # 4 x 87.65 = 350.60 rupees = 35060 paise. Gain 35060 - 30000 = 5060;
    # 5060 / 30000 = 16.8666...% = 1686.66... bps -> 1687.
    assert flexi['basis'] == 'amfi_nav' and flexi['match'] == 'scheme_name' and flexi['scheme_code'] == '900005'
    assert (flexi['value_paise'], flexi['gain_paise'], flexi['gain_bps']) == (35060, 5060, 1687)

    assert rows['synthetic-stock']['basis'] == 'owner_price' and rows['synthetic-stock']['value_paise'] == 120000
    unknown = rows['Unknown Fund']
    assert unknown['basis'] == 'none' and unknown['value_paise'] is None and unknown['fund_code_not_found'] is True
    assert unknown['label'] == 'No current price yet' and unknown['gain_paise'] is None

    # Priced sum, exact before rounding: 129629.535 + 500000.02 + 35060 + 120000 = 784689.555 -> 784690.
    assert body['status'] == 'partial' and body['total_value_paise'] is None and body['known_value_paise'] == 784690
    # Gain over holdings with a cost: 129629.535 + 35060 + 120000 = 284689.535 -> 284690; cost 230000;
    # gain 54690; 54690 / 230000 = 23.7782...% = 2377.82... bps -> 2378.
    assert (body['gain_paise'], body['gain_cost_paise'], body['gain_bps'], body['gain_holdings']) == (54690, 230000, 2378, 3)

    # A second read inside the 12-hour window uses the cached file.
    values(client, owner)
    assert len(fetches) == 1


def test_loss_and_complete_total(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [obs('Example Large Cap', '10.5', fund_code='INF000X01011', cost_basis_paise=100000),
                         obs('Example IDCW', '100', fund_code='900002', cost_basis_paise=500000)])
    body, rows = values(client, owner)
    idcw = rows['Example IDCW']
    # 100 x 45.10 = 4,510 rupees = 451000 paise; loss 451000 - 500000 = -49000; -49000 / 500000 = -9.80% = -980 bps.
    assert (idcw['value_paise'], idcw['gain_paise'], idcw['gain_bps']) == (451000, -49000, -980)
    assert rows['Example Large Cap']['match'] == 'isin'
    # Total 129629.535 + 451000 = 580629.535 -> 580630. Cost 600000.
    # Gain -19370; -19370 / 600000 = -3.228333...% = -322.83 bps -> -323.
    assert body['status'] == 'complete' and body['total_value_paise'] == 580630 and body['known_value_paise'] == 580630
    assert (body['gain_paise'], body['gain_bps']) == (-19370, -323)


def test_na_nav_falls_back_to_the_owners_price(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    # Scheme 900004 has NAV 'N.A.' in the file.
    save(client, owner, [obs('Sample Paused Fund - Growth', '5', fund_code='INF000Y01023',
                             price_paise=1234, price_date='2026-12-01')])
    body, rows = values(client, owner)
    row = rows['Sample Paused Fund - Growth']
    # 5 x Rs 12.34 = Rs 61.70 = 6170 paise.
    assert row['basis'] == 'owner_price' and row['value_paise'] == 6170 and row['label'] == 'Your price on 1 Dec 2026'
    assert row['fund_code_not_found'] is True and body['status'] == 'complete'


def test_old_nav_is_marked_and_a_newer_own_price_wins(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [
        obs('Sample Closed Fund - Growth', '10'),                                                   # NAV of 1 Nov only
        obs('INF000Z01043', '10', account_ref='folio-2', price_paise=1600, price_date='2026-12-10'),   # own price newer
        obs('Sample Closed Fund - Growth', '10', account_ref='folio-3', price_paise=1400, price_date='2026-10-01'),  # older
    ])
    body = values(client, owner)[0]
    rows = {r['account_ref']: r for r in body['holdings']}
    # 1 Nov to 13 Dec is 42 days, more than 7: the NAV is old. 10 x 15.25 = 152.50 rupees = 15250 paise.
    assert rows['folio-1']['basis'] == 'amfi_nav' and rows['folio-1']['stale'] is True
    assert rows['folio-1']['label'] == 'AMFI NAV on 1 Nov 2026 (more than a week old)'
    assert rows['folio-1']['value_paise'] == 15250
    # The owner's price of 10 Dec is newer than the NAV of 1 Nov: 10 x Rs 16 = 16000 paise.
    assert rows['folio-2']['basis'] == 'owner_price' and rows['folio-2']['value_paise'] == 16000
    assert rows['folio-2']['label'] == 'Your price on 10 Dec 2026'
    # The owner's price of 1 Oct is older than the NAV: the old NAV is still the latest price.
    assert rows['folio-3']['basis'] == 'amfi_nav' and rows['folio-3']['value_paise'] == 15250


def test_nav_dated_after_today_is_not_used():
    index = parse_nav_all(FIXTURE)
    row = current_values_service._row(obs('INF000X01011', '1', price_paise=10000, price_date='2026-12-01'),
                                      index, date(2026, 12, 11))
    assert row['basis'] == 'owner_price' and row['value_paise'] == 10000


def test_nav_file_unreachable_falls_back_to_the_owners_price(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, BOOK + [obs('Fund With Own Price', '2', fund_code='900001',
                                    price_paise=12000, price_date='2026-12-09', cost_basis_paise=20000)])

    def blocked():
        raise OSError('proxy 403')
    monkeypatch.setattr(current_values_service, '_cache', AmfiNavCache(fetcher=blocked))
    body, rows = values(client, owner)
    assert body['nav_source']['state'] == 'unavailable'
    # No NAV: the fund with no own price shows nothing, never zero, and is not called "not found".
    assert rows['Example Large Cap']['value_paise'] is None and rows['Example Large Cap']['fund_code_not_found'] is False
    assert rows['Example Large Cap']['label'] == 'No current price yet'
    # The fund with an own price uses it: 2 x Rs 120 = 24000 paise; gain 4000 = 20% = 2000 bps.
    own = rows['Fund With Own Price']
    assert own['basis'] == 'owner_price' and own['label'] == 'Your price on 9 Dec 2026'
    assert (own['value_paise'], own['gain_paise'], own['gain_bps']) == (24000, 4000, 2000)
    assert body['known_value_paise'] == 144000


def test_no_price_at_all_is_not_zero(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [obs('Unlisted Thing', '7', cost_basis_paise=5000)])
    body, rows = values(client, owner)
    row = rows['Unlisted Thing']
    assert row['label'] == 'No current price yet'
    assert (row['value_paise'], row['gain_paise'], row['gain_bps']) == (None, None, None)
    assert body['status'] == 'unavailable'
    assert (body['total_value_paise'], body['known_value_paise'], body['gain_paise']) == (None, None, None)


def test_no_holdings_and_no_download(client, monkeypatch):
    owner = signup(client)
    fetches = preview_on(monkeypatch)
    body = client.get('/portfolio/current-values', headers=owner).json()
    assert body['status'] == 'no_holdings' and body['holdings'] == [] and fetches == []
    assert client.get('/portfolio/current-values').status_code == 401
    assert client.get('/capabilities/current-values', headers=owner).json()['state'] == 'enabled'
    assert client.get('/capabilities/current-values').status_code == 401


def test_set_fund_code_writes_a_new_revision_and_keeps_the_rest(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [obs('Example Large Cap', '10.5'), obs('synthetic-stock', '3')])
    stored_before = client.get('/portfolio/holdings', headers=owner).json()['data']
    assert all('fund_code' not in o for o in stored_before['observations'])  # old shape unchanged

    def put(code, rev, key=None):
        return client.post('/portfolio/holdings/fund-code', headers=owner, json={
            'expected_revision': rev, 'idempotency_key': key or uuid4().hex, 'reason': 'Owner set fund code',
            'account_ref': 'folio-1', 'instrument_id': 'Example Large Cap', 'fund_code': code})

    key = uuid4().hex
    saved = put(' inf000x01011 ', 1, key)
    assert saved.status_code == 200, saved.text
    assert saved.json()['revision'] == 2
    assert put(' inf000x01011 ', 1, key).json()['revision'] == 2          # safe retry
    data = client.get('/portfolio/holdings', headers=owner).json()['data']
    assert data['observations'][0]['fund_code'] == 'INF000X01011'
    assert data['observations'][1] == stored_before['observations'][1]
    assert {k: v for k, v in data.items() if k != 'observations'} == \
        {k: v for k, v in stored_before.items() if k != 'observations'}
    assert values(client, owner)[1]['Example Large Cap']['value_paise'] == 129630

    assert put('not-a-code', 2).status_code == 422
    assert put('900001', 1).status_code == 409                             # stale revision
    cleared = put('', 2)
    assert cleared.status_code == 200 and cleared.json()['revision'] == 3
    assert 'fund_code' not in client.get('/portfolio/holdings', headers=owner).json()['data']['observations'][0]

    missing = client.post('/portfolio/holdings/fund-code', headers=owner, json={
        'expected_revision': 3, 'idempotency_key': uuid4().hex, 'reason': 'Owner set fund code',
        'account_ref': 'folio-1', 'instrument_id': 'nope', 'fund_code': '900001'})
    assert missing.status_code == 404


def test_other_owner_cannot_read_or_set(client, monkeypatch):
    owner, other = signup(client), signup(client)
    preview_on(monkeypatch)
    save(client, owner, BOOK)
    assert values(client, other)[0]['status'] == 'no_holdings'
    response = client.post('/portfolio/holdings/fund-code', headers=other, json={
        'expected_revision': 1, 'idempotency_key': uuid4().hex, 'reason': 'x',
        'account_ref': 'folio-1', 'instrument_id': 'Example Large Cap', 'fund_code': '900001'})
    assert response.status_code == 404


def test_gain_covers_only_holdings_with_a_recorded_cost(client, monkeypatch):
    """Local e2e run, 14 Dec 2026: one holding with no cost (saved as 0) put its whole value into the gain,
    and the overall gain read as thousands of basis points."""
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [obs('Example Large Cap', '10.5', fund_code='900001', cost_basis_paise=100000),
                         obs('synthetic-stock', '3', price_paise=40000, price_date='2026-12-10', cost_basis_paise=0)])
    body, rows = values(client, owner)
    # Known value is every priced holding, as before: 129629.535 + 120000 = 249629.535 -> 249630.
    assert body['total_value_paise'] == body['known_value_paise'] == 249630
    # Gain only over the fund with a cost: 129630 - 100000 = 29630 = 29.63% = 2963 bps (not 149630 / 14963).
    assert (body['gain_paise'], body['gain_cost_paise'], body['gain_bps'], body['gain_holdings']) == (29630, 100000, 2963, 1)
    assert body['gain_scope'] == 'On holdings with a recorded cost'
    # The holding with no recorded cost shows its value but no gain.
    stock = rows['synthetic-stock']
    assert (stock['value_paise'], stock['gain_paise'], stock['gain_bps']) == (120000, None, None)


# ── Health score: "investments so far" counts saved holdings (Dec 15 cross-page check) ──────────────────
PROFILE = dict(age=23, employment_type='salaried', monthly_income='85000', monthly_expenses='52000',
               existing_savings='40000', existing_investments='0', existing_debts='200000',
               monthly_debt_payment='8000', risk_tolerance='moderate', investment_horizon='long', credit_score=742)


def _invest_component(client, headers):
    run = client.post('/analysis', headers=headers, json={'analysis_type': 'full'})
    assert run.status_code == 200, run.text
    return run.json()['results']['health']['components']['investment_rate']


def test_health_score_counts_saved_holdings_value(client, monkeypatch):
    headers = signup(client)
    preview_on(monkeypatch)
    assert client.post('/profile', headers=headers, json=PROFILE).status_code == 200
    # 10.5 x 123.4567 = 1,296.30; 2 x 2,500.0001 = 5,000.00: priced total 6,296.30.
    # 6,296.30 / (85,000 x 12) = 0.617% -> "0.6%". The typed profile figure (0) is smaller, so the holdings count.
    save(client, headers, [BOOK[0], BOOK[1]])
    comp = _invest_component(client, headers)
    assert comp['value'] == "0.6% of a year's income (from your saved holdings on Portfolio)"


def test_health_score_keeps_larger_typed_figure_and_never_adds(client, monkeypatch):
    headers = signup(client)
    preview_on(monkeypatch)
    # Typed 2,04,000 = 20% of a year's income; holdings 6,296.30 are smaller, so the typed figure stays (no sum).
    assert client.post('/profile', headers=headers, json={**PROFILE, 'existing_investments': '204000'}).status_code == 200
    save(client, headers, [BOOK[0], BOOK[1]])
    comp = _invest_component(client, headers)
    assert comp['value'] == "20.0% of a year's income"


def test_health_score_uses_profile_only_when_preview_off(client, monkeypatch):
    headers = signup(client)
    preview_on(monkeypatch)
    assert client.post('/profile', headers=headers, json=PROFILE).status_code == 200
    save(client, headers, [BOOK[0], BOOK[1]])
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', False)
    comp = _invest_component(client, headers)
    assert comp['value'] == "0.0% of a year's income"
