from playwright.sync_api import expect
from urllib.parse import urlsplit
from tests.web.test_ui import live_url, signup, save_profile, advance_profile_to_credit, finish_profile  # noqa: F401


def test_profile_displays_server_validation_field(page, live_url):
    signup(page, live_url)
    save_profile(page)
    page.get_by_role('link', name='Profile').click()
    page.route('**/profile', lambda route: route.fulfill(status=422, json={
        'detail': 'Some fields are invalid.',
        'field_errors': [{'field': 'monthly_income', 'message': 'Synthetic validation error'}],
    }) if route.request.method == 'POST' else route.continue_())
    page.get_by_role('button', name='Save changes').click()
    expect(page.get_by_text('monthly income: Synthetic validation error')).to_be_visible()


def test_profile_names_amount_above_supported_maximum(page, live_url):
    signup(page, live_url)
    save_profile(page)
    page.get_by_role('link', name='Profile').click()
    page.fill('#monthly_income', '100000000000.01')
    page.get_by_role('button', name='Save changes').click()
    expect(page.get_by_role('alert').filter(has_text='monthly income')).to_be_visible()
    expect(page.get_by_text('Enter an amount no greater than ₹1,00,00,00,00,000.')).to_be_visible()


def test_profile_blank_credit_spend_stays_unknown(page, live_url):
    signup(page, live_url)
    advance_profile_to_credit(page, income='65000', expenses='55000')
    with page.expect_request(lambda r: r.url.endswith('/profile') and r.method == 'POST') as request:
        finish_profile(page, credit_spend=None)
    assert request.value.post_data_json['monthly_credit_spend'] is None


def test_onboarding_progress_is_loaded(page, live_url):
    with page.expect_response(lambda r: r.url.endswith('/profile/onboarding') and r.request.method == 'GET') as response:
        signup(page, live_url)
    assert response.value.status == 200


def test_empty_report_exports_and_pdf_fallback(page, live_url):
    signup(page, live_url)
    report = {'id': 'synthetic-report', 'month': '2026-01', 'stale': False, 'snapshot': {'sources': [], 'selected_scope_complete': True, 'metrics': {'income_paise': 0, 'spending_paise': 0, 'recognized_surplus_paise': 0, 'shortfall_paise': 0}}}
    page.route('**/statement-formats', lambda route: route.fulfill(json={'enabled': True}))
    page.route('**/statement-accounts/vector', lambda route: route.fulfill(json={'synthetic': [1, 0]}))
    page.route('**/statement-accounts', lambda route: route.fulfill(json=[{'id': 'synthetic', 'label': 'Synthetic account'}]))
    page.route('**/monthly-reports', lambda route: route.fulfill(json=[report]))
    page.route('**/monthly-reports/synthetic-report/export.pdf', lambda route: route.fulfill(status=409, json={'detail': 'Unavailable'}))
    page.goto(live_url + '/app/#/monthly')
    expect(page.get_by_text('No confirmed entries in this month.')).to_be_visible()
    expect(page.get_by_role('button', name='Download CSV')).to_be_visible()
    page.get_by_role('button', name='Download PDF').click()
    expect(page.get_by_text('A PDF is only available for a current, finished report. If this one is out of date, make a new report, or download the CSV.')).to_be_visible()


def test_profile_layout_at_requested_sizes(page, live_url):
    from pathlib import Path
    signup(page, live_url)
    shots = Path('design/v2/shots-issues')
    shots.mkdir(parents=True, exist_ok=True)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    for width in (1440, 390):
        page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
        for theme in ('light', 'dark'):
            page.evaluate('(theme) => document.documentElement.setAttribute("data-theme", theme)', theme)
            page.screenshot(path=str(shots / f'profile-{width}-{theme}.png'), full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.keyboard.press('Tab')
    assert page.evaluate('document.activeElement !== document.body')
    assert not errors


def test_new_signup_profile_does_not_request_missing_profile(page, live_url):
    requests = []
    page.on('request', lambda request: requests.append(request) if request.url.endswith('/profile') and request.method == 'GET' else None)
    signup(page, live_url)
    expect(page.get_by_role('form', name='Your profile')).to_be_visible()
    assert not requests


def test_profile_status_precedes_load_for_new_and_returning_account(page, live_url):
    from tests.web.test_ui import PASSWORD
    requests = []
    errors = []
    page.on('request', lambda r: requests.append(urlsplit(r.url).path) if r.method == 'GET' and (r.url.endswith('/profile') or r.url.endswith('/profile/status')) else None)
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    email = signup(page, live_url)
    expect(page.get_by_role('form', name='Your profile')).to_be_visible()
    assert requests == ['/profile/status']
    page.get_by_role('button', name='Log out').click()
    page.fill('#email', email)
    page.fill('#password', PASSWORD)
    page.get_by_role('button', name='Log in', exact=True).click()
    expect(page.get_by_role('heading', name='Dashboard')).to_be_visible()
    expect(page.get_by_text('Complete your profile first so we can calculate anything.')).to_be_visible()
    assert all(path == '/profile/status' for path in requests)
    assert len(requests) >= 2
    assert not errors


def test_saved_profile_status_then_profile_load(page, live_url):
    signup(page, live_url)
    save_profile(page)
    # The Dashboard's own status->profile chain can still be in flight here; count only the Profile screen's requests.
    page.wait_for_load_state('networkidle')
    requests = []
    page.on('request', lambda r: requests.append(urlsplit(r.url).path) if r.method == 'GET' and (r.url.endswith('/profile') or r.url.endswith('/profile/status')) else None)
    page.get_by_role('link', name='Profile', exact=False).first.click()
    expect(page.locator('#monthly_income')).not_to_be_empty()
    assert page.locator('#monthly_income').input_value().replace(',', '') == '100000.00'
    assert requests[:2] == ['/profile/status', '/profile']


def test_phone_signup_logout_login_journey(page, live_url):
    from tests.web.test_ui import PASSWORD
    page.set_viewport_size({'width': 390, 'height': 844})
    email = signup(page, live_url)
    page.get_by_role('link', name='Menu').click()
    page.get_by_role('button', name='Log out').click()
    expect(page.get_by_role('heading', name='Welcome back')).to_be_visible()
    page.fill('#email', email)
    page.fill('#password', PASSWORD)
    page.get_by_role('button', name='Log in', exact=True).click()
    expect(page.get_by_role('heading', name='Dashboard')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
