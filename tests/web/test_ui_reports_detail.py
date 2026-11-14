"""Reports detail: report row, input version, sources and assumptions, missing inputs and export state."""
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, save_profile  # noqa: F401


def saved(stale=False):
    return {'found': True, 'status': 'degraded', 'stale': stale, 'completed_at': '2026-11-10T09:00:00+00:00',
            'snapshot': {'available_contribution_paise': 0, 'shortfall_paise': 0, 'surplus_paise': 0,
                         'contribution_reason': 'Nothing to invest.', 'profile_revision': 3,
                         'created_at': '2026-11-09T10:00:00+00:00', 'rule_version': 'cashflow.v1', 'missing_inputs': ['credit_score']},
            'results': {'summary': {'executive_summary': 'Summary text.', 'key_numbers': {}}}}


@pytest.mark.parametrize('width', [320, 390, 1440])
@pytest.mark.parametrize('stale', [False, True])
def test_reports_show_report_row_sources_and_export_state(page, live_url, stale, width):
    page.set_viewport_size({"width": width, "height": 844})
    signup(page, live_url)
    save_profile(page)
    page.route('**/analysis/last', lambda route: route.fulfill(json=saved(stale)))
    page.goto(f'{live_url}/app/#/reports')
    expect(page.get_by_role('heading', name='About this report')).to_be_visible()
    card = page.locator('section').filter(has=page.get_by_role('heading', name='About this report'))
    page.get_by_text('Sources, input versions and limits', exact=True).click()
    expect(card).to_contain_text('Latest saved analysis sections')
    expect(card).to_contain_text('Profile revision 3')
    expect(card).to_contain_text('cashflow.v1')
    expect(card).to_contain_text('Emergency fund target: 6 months')
    expect(card).to_contain_text('Missing from the saved inputs: Credit score.')
    expect(card).to_contain_text('Export: not available for analysis reports yet.')
    expect(card).to_contain_text('snapshot captured 9 Nov 2026')
    expect(card).to_contain_text('sections may come from different runs')
    expect(card).not_to_contain_text('Earlier analyses are not kept')
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
    if stale:
        expect(card).to_contain_text('out of date, run it again')
    else:
        expect(card).not_to_contain_text('out of date')
