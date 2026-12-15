"""Add or remove one holding from the Portfolio page (pilot preview).

Uses the same offline NAV fixture as test_current_values: nothing is downloaded.
Expected values are worked by hand in the comments.
"""
from uuid import uuid4

from backend.core.config import config
from tests.api.test_tenancy import signup
from tests.portfolio.test_current_values import DAY, obs, offline, preview_on, save, values  # noqa: F401


def add(client, headers, revision, **fields):
    body = {'expected_revision': revision, 'idempotency_key': uuid4().hex, 'reason': 'Owner added a holding',
            'account_ref': 'Groww', 'instrument_id': 'Test fund', 'units': '10', **fields}
    return client.post('/portfolio/holdings/add', headers=headers, json=body)


def remove(client, headers, revision, account='Groww', instrument='Test fund'):
    return client.post('/portfolio/holdings/remove', headers=headers, json={
        'expected_revision': revision, 'idempotency_key': uuid4().hex, 'reason': 'Owner removed a holding',
        'account_ref': account, 'instrument_id': instrument})


def test_preview_off_refuses_add_and_remove(client):
    owner = signup(client)
    assert not config.pilot_preview_active
    assert add(client, owner, 0).status_code == 404
    assert remove(client, owner, 0).status_code == 404


def test_first_holding_with_scheme_code_is_valued_from_amfi(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    r = add(client, owner, 0, fund_code='900001', asset_class='equity', cost_basis_paise=100000)
    assert r.status_code == 200, r.text
    assert r.json()['revision'] == 1
    book = client.get('/portfolio/holdings', headers=owner).json()['data']
    assert book['as_of'] == DAY.isoformat() and book['source'] == 'manual' and book['confirmed'] is True
    [o] = book['observations']
    assert o['fund_code'] == '900001' and o['units'] == '10' and o.get('price_paise') is None
    body, rows = values(client, owner)
    row = rows['Test fund']
    # 10 units x NAV 123.4567 = 1,234.567 rupees -> 123,457 paise (half-even).
    assert row['basis'] == 'amfi_nav' and row['value_paise'] == 123457
    # Gain on 1,000 invested: 234.57 rupees, 23.46%.
    assert row['gain_paise'] == 23457 and row['gain_bps'] == 2346
    assert body['status'] == 'complete'


def test_stock_with_own_price_keeps_other_holdings(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    save(client, owner, [obs('Example Large Cap', '1', fund_code='900001')])
    r = add(client, owner, 1, account_ref='Zerodha', instrument_id='Made-up Steel Ltd', units='3', price_paise=25050,
            asset_class='equity')
    assert r.status_code == 200, r.text
    book = client.get('/portfolio/holdings', headers=owner).json()['data']
    names = [o['instrument_id'] for o in book['observations']]
    assert names == ['Example Large Cap', 'Made-up Steel Ltd']
    new = book['observations'][1]
    assert new['price_paise'] == 25050 and new['price_date'] == DAY.isoformat() and new['price_version'] == 1
    _, rows = values(client, owner)
    # 3 x 250.50 = 751.50 rupees.
    assert rows['Made-up Steel Ltd']['basis'] == 'owner_price' and rows['Made-up Steel Ltd']['value_paise'] == 75150
    assert rows['Example Large Cap']['basis'] == 'amfi_nav'


def test_duplicate_bad_code_and_stale_revision_are_refused(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    assert add(client, owner, 0).status_code == 200
    dup = add(client, owner, 1)
    assert dup.status_code == 409 and 'already' in dup.json()['detail']
    assert add(client, owner, 1, instrument_id='Other', fund_code='abc').status_code == 422
    assert add(client, owner, 0, instrument_id='Other').status_code == 409          # revision moved on
    assert add(client, owner, 1, instrument_id='Other', units='-1').status_code == 422
    assert client.get('/portfolio/holdings', headers=owner).json()['revision'] == 1


def test_remove_takes_out_only_that_holding(client, monkeypatch):
    owner = signup(client)
    preview_on(monkeypatch)
    assert add(client, owner, 0).status_code == 200
    assert add(client, owner, 1, instrument_id='Keep me', price_paise=1000).status_code == 200
    r = remove(client, owner, 2)
    assert r.status_code == 200, r.text
    book = client.get('/portfolio/holdings', headers=owner).json()
    assert book['revision'] == 3 and [o['instrument_id'] for o in book['data']['observations']] == ['Keep me']
    assert remove(client, owner, 3).status_code == 404                           # already gone
    # Removing the last one leaves an empty list, which the page shows as no holdings.
    assert remove(client, owner, 3, instrument='Keep me').status_code == 200
    body, rows = values(client, owner)
    assert rows == {} and body['total_holdings'] == 0


def test_other_users_cannot_see_or_change_the_list(client, monkeypatch):
    owner = signup(client)
    other = signup(client)
    preview_on(monkeypatch)
    assert add(client, owner, 0).status_code == 200
    assert remove(client, other, 0).status_code == 404
    assert client.get('/portfolio/holdings', headers=other).status_code == 404
