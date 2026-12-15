from pathlib import Path
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, save_profile  # noqa: F401


def test_profile_response_urls(page, live_url):
    failures = []
    page.on('response', lambda response: failures.append((response.status, response.url)) if response.status == 404 else None)
    signup(page, live_url)
    page.wait_for_timeout(1500)
    assert failures == []  # A new profile now loads without a 404.


def test_health_calculation_explanation(page, live_url):
    signup(page, live_url)
    last = {'found': True, 'status': 'complete', 'stale': False, 'snapshot': {},
            'results': {'health': {'overall_score': 50, 'grade': 'C'}}}
    page.route('**/analysis/last', lambda route: route.fulfill(json=last))
    save_profile(page)
    page.goto(live_url + '/app/#/health')
    explanation = page.locator('section.ui-card').filter(has=page.get_by_role('heading', name='How calculated'))
    expect(explanation).to_contain_text("application's rules")
    for width in (1440, 390):
        page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
        for theme in ('light', 'dark'):
            page.evaluate('(theme) => document.documentElement.setAttribute("data-theme", theme)', theme)
            page.screenshot(path=str(Path('design/v2/shots-issues') / f'health-calculation-{width}-{theme}.png'), full_page=True)


@pytest.mark.parametrize('control', ['Run it again', 'Run analysis again'])
def test_stale_refresh_controls_hold_old_result_and_send_once(page, live_url, control):
    signup(page, live_url)
    page.evaluate('''() => {
      const original = window.fetch;
      window.fe3Calls = 0; window.fe3Done = false;
      window.fetch = (url, options = {}) => {
        if (String(url).endsWith('/analysis/last')) return Promise.resolve(new Response(JSON.stringify({found:true, status:'complete', stale:!window.fe3Done, snapshot:{available_contribution_paise:0}, results:{}}), {status:200, headers:{'Content-Type':'application/json'}}));
        if (String(url).endsWith('/analysis') && options.method === 'POST') {
          window.fe3Calls++;
          return new Promise(resolve => { window.fe3Release = () => { window.fe3Done = true; resolve(new Response('{}', {status:200, headers:{'Content-Type':'application/json'}})); }; });
        }
        return original(url, options);
      };
    }''')
    save_profile(page)
    expect(page.get_by_text('Out of date.', exact=False)).to_be_visible()
    for width in (1440, 390):
        page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
        for theme in ('light', 'dark'):
            page.evaluate('(theme) => document.documentElement.setAttribute("data-theme", theme)', theme)
            page.screenshot(path=str(Path('design/v2/shots-issues') / f'stale-{width}-{theme}.png'), full_page=True)
    page.get_by_role('button', name=control, exact=True).click()
    expect(page.get_by_text('Out of date.', exact=False)).to_be_visible()
    assert page.evaluate('window.fe3Calls') == 1
    expect(page.get_by_role('button', name='Run it again', exact=True)).to_be_disabled()
    page.evaluate('window.fe3Release()')
    expect(page.get_by_text('Out of date.', exact=False)).to_have_count(0)
    assert page.evaluate('window.fe3Calls') == 1
