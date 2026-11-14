"""Valuation distinguishes absent holdings from confirmed empty inventory."""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from backend.models.models import PortfolioRevision
from backend.services import portfolio_service
from tests.api.test_tenancy import signup
from tests.test_stage_e import DAY, book


EMPTY = {
    'status': 'unavailable',
    'total_positions': 0,
    'observations': [],
    'total_value_paise': None,
}


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(portfolio_service, 'today', lambda: DAY)


def test_new_account_returns_explicit_empty_valuation_without_creating_holdings(client):
    owner = signup(client)
    response = client.get('/portfolio/valuation', headers={**owner, 'X-Request-ID': 'W16baseline'})
    assert response.status_code == 200, response.text
    assert response.json() == EMPTY
    assert response.json()['total_value_paise'] is None
    assert client.get('/portfolio/holdings', headers=owner).status_code == 404
    with client.session_factory() as db:
        assert db.query(PortfolioRevision).count() == 0


def test_foreign_and_missing_revisions_keep_identical_404_responses(client):
    owner, other = signup(client), signup(client)
    saved = client.post('/portfolio/holdings', headers=owner, json=book().model_dump(mode='json'))
    assert saved.status_code == 200, saved.text
    headers = {**other, 'X-Request-ID': 'W16scope'}
    foreign = client.get('/portfolio/valuation?revision=1', headers=headers)
    missing = client.get('/portfolio/valuation?revision=999', headers=headers)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json() == {
        'detail': 'Portfolio resource not found.',
        'code': 'not_found',
        'message': 'Portfolio resource not found.',
        'request_id': 'W16scope',
        'retryable': False,
        'field_errors': [],
    }
    # The other owner's latest read must neither expose holdings nor infer zero.
    assert client.get('/portfolio/valuation', headers=other).json() == EMPTY
    assert client.get('/portfolio/valuation?revision=999', headers=owner).status_code == 404


@pytest.mark.parametrize('holdings_case', ['priced', 'missing_price', 'stale', 'confirmed_empty'])
def test_existing_holdings_response_is_unchanged(client, monkeypatch, holdings_case):
    owner = signup(client)
    request = book(observations=[]) if holdings_case == 'confirmed_empty' else book()
    if holdings_case == 'missing_price':
        request.data.observations[0].price_paise = None
    saved = client.post('/portfolio/holdings', headers=owner, json=request.model_dump(mode='json'))
    assert saved.status_code == 200, saved.text
    day = DAY + timedelta(days=1) if holdings_case == 'stale' else DAY
    # Golden response captured from the existing service before the contract change.
    expected = {
        'holdings_revision': 1, 'rule_version': 'portfolio-metrics.v2',
        'status': 'complete', 'as_of': day.isoformat(), 'currency': 'INR',
        'priced_positions': 1, 'total_positions': 1, 'missing_price_observations': [],
        'known_subtotal_paise': 100000, 'total_value_paise': 100000,
        'asset_class_paise': {'equity': 100000}, 'issuer_paise': {'issuer-A': 100000},
        'unknown_class_paise': 0, 'unknown_issuer_paise': 0, 'issuer_hhi': '1',
        'largest_issuer_share': '1', 'concentration_scope': 'priced subset only',
        'low_risk_claim': False, 'absolute_gain_paise': 20000,
        'xirr': None, 'twr': None, 'benchmark': None,
        'performance_status': 'unavailable: dated flows/valuations and corporate-action support required',
        'source_revision_vector': {'0': {'source_id': 'owner-price', 'version': 1,
                                         'price_date': DAY.isoformat()}},
        'dated_total_value_paise': 100000, 'observation_date': DAY.isoformat(),
        'stale': False, 'verification': 'owner_confirmed_unverified',
        'inventory_complete_declared': True, 'coverage': ['owner_confirmed_unverified'],
        'verified_net_worth_eligible': False,
        'concentration_method': 'Issuer HHI=sum((issuer value/priced value)^2); unknown issuer separately labelled.',
        'observations': saved.json()['data']['observations'],
    }
    if holdings_case in ('missing_price', 'stale', 'confirmed_empty'):
        expected.update(priced_positions=0, known_subtotal_paise=0,
                        asset_class_paise={}, issuer_paise={}, issuer_hhi=None,
                        largest_issuer_share=None, absolute_gain_paise=None)
    if holdings_case in ('missing_price', 'stale'):
        expected.update(status='unavailable', missing_price_observations=['0'],
                        total_value_paise=None)
    if holdings_case == 'missing_price':
        expected['dated_total_value_paise'] = None
    elif holdings_case == 'stale':
        expected.update(status='partial', stale=True,
                        coverage=['owner_confirmed_unverified', 'stale_observations'])
        # Preserve current-day validation while testing a historical book.
        monkeypatch.setattr(portfolio_service, 'today', lambda: day)
    elif holdings_case == 'confirmed_empty':
        expected.update(total_positions=0, source_revision_vector={},
                        total_value_paise=0, dated_total_value_paise=0)
    for suffix in ('', '&revision=1'):
        response = client.get(f'/portfolio/valuation?as_of={day.isoformat()}{suffix}', headers=owner)
        assert response.status_code == 200, response.text
        assert response.json() == expected


def test_missing_owner_scope_still_returns_404(client):
    with client.session_factory() as db:
        with pytest.raises(HTTPException) as error:
            portfolio_service.valuation(db, -1)
        assert error.value.status_code == 404
        assert error.value.detail == 'Portfolio resource not found.'


def test_empty_valuation_preserves_authentication_and_date_validation(client):
    assert client.get('/portfolio/valuation').status_code == 401
    owner = signup(client)
    assert client.get('/portfolio/valuation?revision=1', headers=owner).status_code == 404
    assert client.get('/portfolio/valuation?revision=0', headers=owner).status_code == 422
    response = client.get(f'/portfolio/valuation?as_of={(DAY + timedelta(days=1)).isoformat()}',
                          headers=owner)
    assert response.status_code == 422
    assert response.json()['detail'] == 'Future valuation date unsupported.'
