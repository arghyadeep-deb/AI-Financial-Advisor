from playwright.sync_api import expect
from tests.web.test_ui import PASSWORD, live_url, signup  # noqa: F401


def test_draft_partial_reopens_with_exact_values_and_blank(page, live_url):
    email = signup(page, live_url)
    page.fill('#monthly_income', '65000.23')
    page.fill('#monthly_expenses', '55000.01')
    with page.expect_request(lambda r: r.url.endswith('/profile/onboarding') and r.method == 'PUT') as request:
        page.get_by_role('button', name='Save and continue').click()
    assert request.value.post_data_json['draft_essentials']['monthly_debt_payment'] is None
    expect(page.get_by_role('heading', name='Savings and reserves')).to_be_visible()
    page.reload()
    page.fill('#email', email)
    page.fill('#password', PASSWORD)
    page.get_by_role('button', name='Log in', exact=True).click()
    expect(page.get_by_role('heading', name='Dashboard')).to_be_visible()
    page.goto(live_url + '/app/#/profile')
    expect(page.get_by_role('heading', name='Savings and reserves')).to_be_visible()
    page.get_by_role('button', name='Back').click()
    expect(page.locator('#monthly_income')).to_have_value('65000.23')
    expect(page.locator('#monthly_expenses')).to_have_value('55000.01')
    expect(page.locator('#monthly_debt_payment')).to_have_value('')


def advance_to_credit(page):
    page.fill('#monthly_income', '65000')
    page.fill('#monthly_expenses', '55000')
    page.get_by_role('button', name='Save and continue').click()
    page.get_by_role('heading', name='Savings and reserves').wait_for()
    page.get_by_role('button', name='Save and continue').click()
    page.fill('#age', '30')
    page.select_option('#employment_type', 'salaried')
    page.get_by_role('button', name='Save and continue').click()
    page.get_by_role('heading', name='Credit', exact=True).wait_for()


def test_skip_optional_credit(page, live_url):
    signup(page, live_url)
    advance_to_credit(page)
    with page.expect_request(lambda r: r.url.endswith('/profile/onboarding') and r.method == 'PUT') as request:
        page.get_by_role('button', name='Skip this section').click()
    assert 'credit' in request.value.post_data_json['skipped_optional_sections']
    expect(page.get_by_role('heading', name='Goals', exact=True)).to_be_visible()


def test_stale_draft_reloads_and_shows_message(page, live_url):
    signup(page, live_url)
    page.fill('#monthly_income', '65000')
    page.fill('#monthly_expenses', '55000')
    page.route('**/profile/onboarding', lambda route: route.fulfill(status=409, json={'detail': 'onboarding_revision_conflict'}) if route.request.method == 'PUT' else route.continue_())
    with page.expect_response(lambda r: r.url.endswith('/profile/onboarding') and r.request.method == 'GET'):
        page.get_by_role('button', name='Save and continue').click()
    expect(page.get_by_text('Progress changed elsewhere.', exact=False)).to_be_visible()
    expect(page.locator('#monthly_income')).to_have_value('65000')


