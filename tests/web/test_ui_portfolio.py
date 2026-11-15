"""Owned synthetic portfolio observations through the real API."""
from datetime import timedelta
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, tracker, signup  # noqa: F401


def seed_holdings(page, live_url, token, missing=True):
    from backend.services.portfolio_service import today
    day = today()
    quoted = {'account_ref': 'SYNTH_PF', 'instrument_id': 'SyntheticA', 'issuer_id': 'SyntheticIssuer',
              'asset_class': 'equity', 'units': '2', 'observation_date': day.isoformat(),
              'price_paise': 12345, 'price_date': day.isoformat(), 'price_source': 'synthetic_fixture',
              'price_version': 1, 'price_expires': (day + timedelta(days=1)).isoformat()}
    observations = [quoted]
    if missing:
        observations.append({'account_ref': 'SYNTH_PF', 'instrument_id': 'SyntheticMissing', 'units': '1', 'observation_date': day.isoformat()})
    response = page.request.post(live_url + '/portfolio/holdings', headers={'Authorization': 'Bearer ' + token}, data={
        'expected_revision': 0, 'idempotency_key': 'portfolio-ui-fixture', 'reason': 'Synthetic browser fixture',
        'data': {'confirmed': True, 'source': 'manual', 'as_of': day.isoformat(), 'observations': observations}})
    assert response.status == 200


def test_partial_valuation_sources_and_concentration(page, live_url, tracker):
    signup(page, live_url)
    seed_holdings(page, live_url, tracker['token'])
    response = page.request.get(live_url + '/portfolio/valuation', headers={'Authorization': 'Bearer ' + tracker['token']}).json()
    page.get_by_text('More areas', exact=True).click()
    page.get_by_role('link', name='Investment portfolio', exact=True).click()
    area = page.locator('section.ui-card').filter(has=page.get_by_role('heading', name='Observed holdings', exact=True))
    expect(area).to_contain_text('Valuation status: partial')
    expect(area).to_contain_text('Total value: unknown')
    expect(area).to_contain_text('known subtotal (priced subset): ₹246.90')
    expect(area).to_contain_text(response['concentration_method'])
    expect(area).to_contain_text('Concentration scope: priced subset only. No low-risk claim.')
    expect(area).to_contain_text('largest issuer share: 1')
    page.get_by_text('SyntheticMissing • SYNTH_PF', exact=True).click()
    expect(area.get_by_text('Unit price: unknown', exact=False)).to_be_visible()
    expect(area.get_by_text('Quote status: unavailable', exact=False)).to_be_visible()
    page.get_by_text('SyntheticA • SYNTH_PF', exact=True).click()
    expect(area.get_by_text('Unit price: ₹123.45', exact=False)).to_contain_text('synthetic_fixture')


@pytest.mark.parametrize('status', [404, 503])
def test_portfolio_unavailable_notice(page, live_url, status):
    signup(page, live_url)
    page.route('**/portfolio/valuation*', lambda route: route.fulfill(status=status, json={'detail': 'Unavailable'}))
    page.get_by_text('More areas', exact=True).click()
    page.get_by_role('link', name='Investment portfolio', exact=True).click()
    expect(page.get_by_text('This feature is not available yet, or the resource is missing or not shared with you.', exact=True)).to_be_visible()


def test_unavailable_valuation_never_becomes_zero(page, live_url, tracker):
    signup(page, live_url)
    from backend.services.portfolio_service import today
    day = today().isoformat()
    response = page.request.post(live_url + '/portfolio/holdings', headers={'Authorization': 'Bearer ' + tracker['token']}, data={
        'expected_revision': 0, 'idempotency_key': 'unpriced-fixture', 'reason': 'Synthetic unpriced fixture',
        'data': {'confirmed': True, 'source': 'manual', 'as_of': day, 'observations': [
            {'account_ref': 'SYNTH', 'instrument_id': 'Unpriced', 'units': '1', 'observation_date': day}]}})
    assert response.status == 200
    page.get_by_text('More areas', exact=True).click()
    page.get_by_role('link', name='Investment portfolio', exact=True).click()
    area = page.locator('section.ui-card').filter(has=page.get_by_role('heading', name='Observed holdings', exact=True))
    expect(area.get_by_text('Total value', exact=True)).to_be_visible()
    expect(area.get_by_text('Unknown', exact=True)).to_be_visible()
    expect(area.get_by_text('Not available', exact=True)).to_be_visible()
    expect(area).to_contain_text('A missing price is never counted as zero.')
    expect(area).to_contain_text('Valuation status: unavailable')
    expect(area).to_contain_text('Total value: unknown')


def test_legacy_zero_capacity_hides_investment_instructions(page, live_url):
    from tests.web.test_ui import save_profile
    signup(page, live_url)
    legacy = {'found': True, 'status': 'complete', 'stale': False,
              'snapshot': {'available_contribution_paise': 0},
              'results': {'investment': {'key_advice': 'Start SIP immediately', 'portfolio_allocation': {'crypto': 2, 'equity': 98}},
                          'summary': {'executive_summary': 'Start SIP immediately', 'top_priorities': ['Buy gold now']}}}
    page.route('**/analysis/last', lambda route: route.fulfill(json=legacy))
    save_profile(page)
    expect(page.get_by_text('Nothing to invest each month right now.', exact=False).first).to_be_visible()
    expect(page.get_by_text('Start SIP immediately', exact=False)).to_have_count(0)
    expect(page.get_by_text('Buy gold now', exact=False)).to_have_count(0)
    page.evaluate("location.hash = '#/portfolio'")
    expect(page.get_by_text('Start SIP immediately', exact=False)).to_have_count(0)
    expect(page.get_by_text('Crypto', exact=False)).to_have_count(0)





def synthetic_valuation(**over):
    body = {'status': 'partial', 'holdings_revision': 1, 'as_of': '2026-11-15', 'observation_date': '2026-11-15', 'stale': False,
            'total_positions': 2, 'priced_positions': 1, 'total_value_paise': None, 'known_subtotal_paise': 24690,
            'dated_total_value_paise': None, 'asset_class_paise': {'equity': 24690}, 'issuer_paise': {}, 'coverage': ['owner_confirmed_unverified', 'inventory_incomplete'],
            'verification': 'owner_confirmed_unverified', 'concentration_scope': 'priced subset only', 'concentration_method': 'Synthetic method.',
            'performance_status': 'unavailable: dated flows/valuations and corporate-action support required',
            'missing_price_observations': ['1'], 'superseded': False,
            'position_valuations': [
                {'instrument_id': 'SyntheticA', 'account_ref': 'SYNTH_PF', 'value_paise': 24690, 'missing_inputs': []},
                {'instrument_id': 'SyntheticMissing', 'account_ref': 'SYNTH_PF', 'value_paise': None, 'missing_inputs': ['price', 'price_date']}],
            'observations': [
                {'account_ref': 'SYNTH_PF', 'instrument_id': 'SyntheticA', 'units': '2', 'currency': 'INR', 'observation_date': '2026-11-15', 'closed': False, 'price_paise': 12345, 'price_date': '2026-11-15', 'price_source': 'synthetic_fixture', 'price_version': 1, 'asset_class': 'equity', 'issuer_id': 'SyntheticIssuer'},
                {'account_ref': 'SYNTH_PF', 'instrument_id': 'SyntheticMissing', 'units': '1', 'currency': 'INR', 'observation_date': '2026-11-15', 'closed': False}]}
    body.update(over)
    return body


def open_portfolio(page, live_url, valuation):
    page.route('**/portfolio/valuation*', lambda route: route.fulfill(json=valuation))
    signup(page, live_url)
    page.evaluate("location.hash = '#/portfolio'")
    return page.locator('section.ui-card').filter(has=page.get_by_role('heading', name='Observed holdings', exact=True))


def test_partial_coverage_in_words_with_missing_inputs_and_plain_returns_line(page, live_url):
    area = open_portfolio(page, live_url, synthetic_valuation())
    expect(area).to_contain_text('Partial: some holdings have no usable price or date')
    expect(area).to_contain_text('SyntheticMissing • SYNTH_PF: no value shown, missing price, price date.')
    expect(area).to_contain_text('Returns: not available.')
    expect(area).to_contain_text('make no comparison with an index')
    expect(area).to_contain_text('Nothing here is advice to buy or sell.')
    expect(area.get_by_text('unavailable: dated flows', exact=False)).to_have_count(0)
    expect(area.get_by_text('Unknown', exact=True)).to_be_visible()   # the total is unknown, not zero


def test_unavailable_valuation_says_so_and_shows_no_zero_total(page, live_url):
    area = open_portfolio(page, live_url, synthetic_valuation(status='unavailable', priced_positions=0, known_subtotal_paise=None, asset_class_paise={}, position_valuations=[]))
    expect(area).to_contain_text('Not available: no holding has a dated price yet')
    expect(area.get_by_text('Unknown', exact=True)).to_be_visible()
    expect(area.get_by_text('₹0.00', exact=False)).to_have_count(0)


def test_superseded_valuation_is_flagged(page, live_url):
    area = open_portfolio(page, live_url, synthetic_valuation(superseded=True))
    expect(area).to_contain_text('A newer list of holdings exists.')


def test_what_if_is_labelled_unsaved_and_observed_holdings_stay_separate(page, live_url, tracker):
    from tests.web.test_ui import save_profile
    page.route('**/portfolio/valuation*', lambda route: route.fulfill(json=synthetic_valuation()))
    signup(page, live_url)
    save_profile(page)
    page.evaluate("location.hash = '#/portfolio'")
    area = page.locator('section.ui-card').filter(has=page.get_by_role('heading', name='Observed holdings', exact=True))
    expect(area).to_contain_text('Partial:')
    page.get_by_role('button', name='Try these preferences').click()
    expect(page.get_by_text('What-if result')).to_be_visible(timeout=60000)
    expect(page.get_by_text('Your saved profile and saved results are unchanged.', exact=False)).to_be_visible()
    # The what-if sits outside the observed card, and the observed card is unchanged by it.
    assert area.get_by_text('What-if result').count() == 0
    expect(area).to_contain_text('Partial:')
    expect(area).to_contain_text('A what-if on this page is a separate, unsaved calculation')
