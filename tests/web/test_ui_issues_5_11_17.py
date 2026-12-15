from pathlib import Path
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_navigation_labels_and_unavailable_secondary(page, live_url):
    page.route('**/statement-formats', lambda route: route.fulfill(json={'enabled': False}))
    signup(page, live_url)
    nav = page.get_by_role('navigation', name='Main')
    expect(nav.get_by_role('link', name='Budget plan')).to_be_visible()
    expect(nav.get_by_role('link', name='Investment portfolio')).to_be_visible()
    expect(nav.get_by_role('link', name='Analysis reports')).to_be_visible()
    expect(nav.get_by_role('link', name='Statements')).to_be_hidden()
    nav.get_by_text('More areas').click()
    expect(nav.get_by_role('link', name='Statements')).to_be_visible()


def test_settings_unknown_consent_is_not_reported_as_denied(page, live_url):
    signup(page, live_url)
    page.route('**/privacy/consents', lambda route: route.fulfill(json={}))
    page.goto(live_url + '/app/#/settings')
    expect(page.get_by_text('Current choice: Not recorded')).to_have_count(2)


def test_issue_screens(page, live_url):
    signup(page, live_url)
    shots = Path('design/v2/shots-issues')
    shots.mkdir(parents=True, exist_ok=True)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    for theme in ('light', 'dark'):
        page.emulate_media(color_scheme=theme)
        for width in (1440, 390):
            page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
            screens = [('11-navigation', 'more' if width == 390 else 'dashboard', 'More' if width == 390 else 'Dashboard'),
                       ('17-settings', 'settings', 'Settings'), ('17-budgets', 'planning', 'Plan'),
                       ('17-reports', 'reports', 'Reports'), ('17-transactions', 'statements', 'Statements')]
            for issue, route, heading in screens:
                page.goto(live_url + '/app/#/' + route)
                expect(page.get_by_role('heading', name=heading, exact=True)).to_be_visible()
                page.wait_for_load_state('networkidle')
                page.screenshot(path=str(shots / f'issue{issue}-{width}-{theme}-after.png'), full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), (issue, width, theme)
                assert errors == [], (issue, width, theme, errors)


def test_refresh_controls_share_action_and_block_duplicate_requests(page, live_url):
    from tests.web.test_ui import save_profile
    signup(page, live_url)
    page.evaluate("""() => {
      const original = window.fetch;
      window.runCount = 0;
      window.fetch = (url, options = {}) => {
        if (String(url).endsWith('/analysis/last')) return Promise.resolve(new Response(JSON.stringify({found:true, status:'complete', stale:true, snapshot:{}, results:{}}), {status:200, headers:{'Content-Type':'application/json'}}));
        if (String(url).endsWith('/analysis') && options.method === 'POST') {
          window.runCount++;
          return new Promise(resolve => { window.finishRun = () => resolve(new Response('{}', {status:200, headers:{'Content-Type':'application/json'}})); });
        }
        return original(url, options);
      };
    }""")
    save_profile(page)
    header = page.get_by_role('button', name='Run analysis again')
    banner = page.get_by_role('button', name='Run it again', exact=True)
    expect(banner).to_be_visible()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    shots = Path('design/v2/shots-issues')
    shots.mkdir(parents=True, exist_ok=True)
    for theme in ('light', 'dark'):
        page.emulate_media(color_scheme=theme)
        for width in (1440, 390):
            page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
            page.screenshot(path=str(shots / f'issue5-dashboard-{width}-{theme}-after.png'), full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
            assert errors == []
    for control in (header, banner):
        before = page.evaluate('window.runCount')
        control.click()
        expect(page.get_by_role('button', name='Analysing…')).to_be_disabled()
        expect(banner).to_be_disabled()
        page.evaluate("""() => { document.querySelectorAll('button').forEach(b => { if (['Run it again', 'Analysing…'].includes(b.textContent.trim())) b.click(); }); }""")
        assert page.evaluate('window.runCount') == before + 1
        page.evaluate('window.finishRun()')
        expect(header).to_be_enabled()


def test_stale_result_survives_failed_reload(page, live_url):
    from tests.web.test_ui import save_profile
    signup(page, live_url)
    page.evaluate("""() => {
      const original = window.fetch; window.testReload = false;
      window.fetch = (url, options = {}) => {
        if (String(url).endsWith('/analysis/last')) return Promise.resolve(window.testReload
          ? new Response('{}', {status: 503, headers: {'Content-Type':'application/json'}})
          : new Response(JSON.stringify({found:true, status:'complete', stale:true, snapshot:{}, results:{}}), {status:200, headers:{'Content-Type':'application/json'}}));
        if (String(url).endsWith('/analysis') && options.method === 'POST') { window.testReload = true; return Promise.resolve(new Response('{}', {status:200, headers:{'Content-Type':'application/json'}})); }
        return original(url, options);
      };
    }""")
    save_profile(page)
    expect(page.get_by_text('Out of date.', exact=False)).to_be_visible()
    page.get_by_role('button', name='Run it again', exact=True).click()
    expect(page.get_by_role('button', name='Run analysis again')).to_be_enabled()
    expect(page.get_by_text('Out of date.', exact=False)).to_be_visible()
