from tests.portfolio.test_metrics import position, DAY
from engines.portfolio import metrics


def test_position_drilldown_explains_each_coverage_failure():
    positions = (position(), position('missing', price_paise=None),
                 position('foreign', currency='USD'), position('stale', expires=DAY))
    result = metrics(positions, as_of=DAY)
    known, missing, foreign, stale = result['position_valuations']
    assert known['value_paise'] == 25000 and known['exact_value_fraction_paise'] == '25000'
    assert missing['missing_inputs'] == ['missing_price'] and missing['value_paise'] is None
    assert foreign['missing_inputs'] == ['unsupported_currency']
    assert stale['missing_inputs'] == ['expired_price']
    assert result['total_value_paise'] is None and result['issuer_hhi'] is None


def test_api_details_are_opt_in_and_authorized(client, monkeypatch):
    from backend.services import portfolio_service
    from tests.api.test_tenancy import signup
    from tests.test_stage_e import book
    monkeypatch.setattr(portfolio_service, 'today', lambda: DAY)
    owner = signup(client)
    assert client.post('/portfolio/holdings', headers=owner, json=book().model_dump(mode='json')).status_code == 200
    standard = client.get('/portfolio/valuation', headers=owner).json()
    detailed = client.get('/portfolio/valuation?details=true', headers=owner).json()
    assert 'position_valuations' not in standard
    assert detailed['position_valuations'][0]['value_paise'] == 100000
    assert detailed['holdings_snapshot_id'] and not detailed['superseded']
    assert {k: v for k, v in detailed.items() if k not in {
        'position_valuations', 'holdings_snapshot_id', 'superseded'}} == standard
    assert client.get('/portfolio/valuation?details=true').status_code == 401
