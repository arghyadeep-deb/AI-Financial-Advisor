from playwright.sync_api import expect
from tests.web.test_ui import live_url, tracker  # noqa: F401


def test_sample_reserve_and_allocation_follow_scenario_contract(page, live_url, tracker):
    page.goto(f'{live_url}/app/#/demo')
    expect(page.get_by_text('3.4 months', exact=False).first).to_be_visible()
    expect(page.get_by_text('₹2,10,000', exact=False).first).to_be_visible()
    assert page.get_by_text('crypto', exact=False).count() == 0
    assert page.get_by_text('Suggested split', exact=False).count() == 0

import pytest
from tests.web.test_ui import signup, save_profile


@pytest.mark.parametrize('capacity', [0, None])
def test_saved_narratives_withheld_without_positive_capacity(page, live_url, capacity):
    signup(page, live_url)
    save_profile(page)
    snapshot = {'available_contribution_paise': capacity, 'shortfall_paise': 0,
                'contribution_reason': 'Payment is missing.'}
    advice = 'Start SIP immediately'
    last = {'found': True, 'status': 'complete', 'snapshot': snapshot,
            'results': {'health': {'overall_score': 50, 'grade': 'C', 'priority_actions': [advice]},
                        'investment': {'key_advice': advice, 'emergency_fund_status': {'action': advice},
                                       'portfolio_allocation': {'equity': 100}, 'monthly_sip_plan': []},
                        'summary': {'executive_summary': advice, 'quick_wins': [advice],
                                    'top_priorities': [advice], 'personalized_message': advice},
                        'optimizer': {'optimization_opportunities': [advice]},
                        'simulation': {'key_insight': advice}}}
    page.route('**/analysis/last', lambda route: route.fulfill(json=last))
    page.goto(f'{live_url}/app/#/health')
    for route in ('dashboard', 'portfolio', 'reports'):
        page.goto(f'{live_url}/app/#/{route}')
        expect(page.get_by_text('Nothing to invest each month right now.' if capacity == 0 else "We can't work out a safe amount yet.", exact=False).first).to_be_visible()
        assert page.get_by_text(advice, exact=False).count() == 0
        if route == 'reports':
            for tab in ('Health', 'Investment', 'Ways to improve', 'Growth outlook'):
                page.get_by_role('tab', name=tab).click()
                assert page.get_by_text(advice, exact=False).count() == 0


def test_mobile_public_header_exposes_login(page, live_url):
    page.set_viewport_size({'width': 360, 'height': 740})
    page.goto(f'{live_url}/app/#/')
    expect(page.locator('.l3-header').get_by_role('link', name='Log in', exact=True)).to_be_visible()
