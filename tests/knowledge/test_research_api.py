from sqlalchemy import func, select
import pytest

from backend.core.telemetry import events
from backend.models.models import Base
from tests.api.test_tenancy import signup


COMMON = dict(as_of='2026-11-15', currency='INR', units='paise', basis='standalone',
              period_start='2026-01-01', period_end='2026-12-31')


def test_scenario_api_exact_read_only_retry_and_publication_gate(client, monkeypatch):
    import socket
    def forbidden(*args, **kwargs):
        pytest.fail('Research attempted network access')
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    a, b = signup(client), signup(client)
    def counts():
        with client.session_factory() as db:
            return {name: db.scalar(select(func.count()).select_from(table))
                    for name, table in Base.metadata.tables.items()}
    before = counts()
    inputs = COMMON | dict(kind='dcf', cashflows_paise=[110, 121], discount='0.1')
    first = client.post('/research/scenarios', headers=a, json=inputs)
    assert first.status_code == 200 and first.headers['cache-control'] == 'no-store'
    data = first.json()
    assert data['value_paise_unrounded'] == '200'
    assert data['inputs'] == inputs and data['source'] == 'user_assumptions'
    assert not data['personalized_advice_enabled'] and not data['research_publication_enabled']
    assert client.post('/research/scenarios', headers=a, json=inputs).json() == data
    assert client.post('/research/scenarios', headers=b, json=inputs).json() == data
    # Each request uses only its explicit inputs, with no account/profile reads.
    changed = client.post('/research/scenarios', headers=b,
        json=inputs | {'cashflows_paise': [220, 242]}).json()
    assert changed['value_paise_unrounded'] == '400'
    for headers in (a, b):
        gate = client.get('/research/reports', headers=headers)
        assert gate.status_code == 200 and gate.json()['status'] == 'gated'
    assert counts() == before
    assert 'cashflows_paise' not in str(events) and 'value_paise_unrounded' not in str(events)


@pytest.mark.parametrize('specific,expected', [
    ({'kind': 'ratio', 'numerator_paise': 300, 'denominator_paise': 200}, ('complete', '1.5')),
    ({'kind': 'ratio', 'numerator_paise': 300, 'denominator_paise': 0}, ('unavailable', None)),
    ({'kind': 'ratio', 'numerator_paise': None, 'denominator_paise': 200}, ('unavailable', None)),
    ({'kind': 'dcf', 'cashflows_paise': [], 'discount': '0.1'}, ('unavailable', None)),
    ({'kind': 'dcf', 'cashflows_paise': None, 'discount': '0.1'}, ('unavailable', None)),
    ({'kind': 'bond', 'face_paise': 1000, 'coupon_paise': 0, 'years': 2, 'yield_rate': '0'}, ('complete', '1000')),
    ({'kind': 'bond', 'face_paise': None, 'coupon_paise': 100, 'years': 2, 'yield_rate': '0.1'}, ('unavailable', None)),
])
def test_scenario_api_independent_values_and_undefined(client, specific, expected):
    response = client.post('/research/scenarios', headers=signup(client), json=COMMON | specific)
    assert response.status_code == 200, response.text
    data = response.json()
    key = 'ratio' if specific['kind'] == 'ratio' else 'value_paise_unrounded'
    assert (data['status'], data[key]) == expected
    assert data['kind'] == 'assumption_scenario' and data['inputs']['basis'] == 'standalone'


@pytest.mark.parametrize('change', [{'discount': 0.1}, {'discount': 'NaN'}, {'discount': '-1'},
    {'cashflows_paise': [True]}, {'cashflows_paise': [1.5]}, {'cashflows_paise': [10**19]},
    {'cashflows_paise': [100] * 101}, {'currency': 'USD'}, {'units': 'rupees'},
    {'basis': 'unknown'}, {'period_start': '2027-01-01'}, {'owner_id': 2},
    {'instrument_id': 'SYNTH-STOCK'}, {'action': 'trade'}, {'kind': 'guaranteed_return'}])
def test_scenario_api_invalid_or_advice_input_rejected(client, change):
    inputs = COMMON | dict(kind='dcf', cashflows_paise=[110, 121], discount='0.1') | change
    assert client.post('/research/scenarios', headers=signup(client), json=inputs).status_code == 422


def test_bond_aggregate_payment_bound_is_validation_error(client):
    inputs = COMMON | dict(kind='bond', face_paise=10**18, coupon_paise=1, years=1, yield_rate='0.1')
    assert client.post('/research/scenarios', headers=signup(client), json=inputs).status_code == 422
