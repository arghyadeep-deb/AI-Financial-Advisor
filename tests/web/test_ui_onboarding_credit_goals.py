from playwright.sync_api import expect
from tests.web.test_ui import PASSWORD, live_url, signup  # noqa: F401
from tests.web.test_ui_onboarding_draft import advance_to_credit


def reopen(page, live_url, email):
    page.reload()
    page.fill('#email', email)
    page.fill('#password', PASSWORD)
    page.get_by_role('button', name='Log in', exact=True).click()
    expect(page.get_by_role('heading', name='Dashboard')).to_be_visible()
    page.goto(live_url + '/app/#/profile')


def test_blank_credit_remains_unknown_after_reopen(page, live_url):
    email = signup(page, live_url)
    advance_to_credit(page)
    with page.expect_request(lambda r: r.url.endswith('/profile/onboarding') and r.method == 'PUT') as req:
        page.get_by_role('button', name='Save and continue').click()
    assert req.value.post_data_json['draft_essentials']['credit_score'] is None
    reopen(page, live_url, email)
    expect(page.get_by_role('heading', name='Goals', exact=True)).to_be_visible()
    page.get_by_role('button', name='Back').click()
    expect(page.locator('#credit_score')).to_have_value('')
    expect(page.get_by_text('Unknown', exact=True)).to_be_visible()


def test_credit_and_goals_survive_reopen(page, live_url):
    email = signup(page, live_url)
    advance_to_credit(page)
    page.fill('#credit_score', '740')
    page.fill('#monthly_credit_spend', '11824657.23')
    page.get_by_role('button', name='Save and continue').click()
    page.fill('#financial_goals', 'house, retirement')
    with page.expect_request(lambda r: r.url.endswith('/profile/onboarding') and r.method == 'PUT') as req:
        page.get_by_role('button', name='Save and continue').click()
    draft = req.value.post_data_json['draft_essentials']
    assert draft['credit_score'] == 740
    assert draft['monthly_credit_spend'] == '11824657.23'
    assert draft['financial_goals'] == ['house', 'retirement']
    reopen(page, live_url, email)
    expect(page.get_by_role('heading', name='Create your profile')).to_be_visible()
    page.get_by_role('button', name='Back').click()
    expect(page.locator('#financial_goals')).to_have_value('house, retirement')
    page.get_by_role('button', name='Back').click()
    expect(page.locator('#credit_score')).to_have_value('740')
    expect(page.locator('#monthly_credit_spend')).to_have_value('11824657.23')


def test_skipped_credit_is_allowed(page, live_url):
    email = signup(page, live_url)
    advance_to_credit(page)
    with page.expect_request(lambda r: r.url.endswith('/profile/onboarding') and r.method == 'PUT') as req:
        page.get_by_role('button', name='Skip this section').click()
    assert 'credit' in req.value.post_data_json['skipped_optional_sections']
    reopen(page, live_url, email)
    expect(page.get_by_role('heading', name='Goals', exact=True)).to_be_visible()


def test_profile_creation_requires_risk_and_horizon(page, live_url):
    signup(page, live_url)
    advance_to_credit(page)
    page.get_by_role('button', name='Save and continue').click()
    page.fill('#financial_goals', 'house')
    page.get_by_role('button', name='Save and continue').click()
    page.get_by_role('button', name='Create profile').click()
    expect(page.get_by_text('Choose your risk comfort and time horizon', exact=False)).to_be_visible()
    page.select_option('#risk_tolerance', 'moderate')
    page.get_by_role('button', name='Create profile').click()
    expect(page.get_by_text('Choose your risk comfort and time horizon', exact=False)).to_be_visible()
    page.select_option('#investment_horizon', 'long')
    with page.expect_response(lambda r: r.url.endswith('/profile') and r.request.method == 'POST') as response:
        page.get_by_role('button', name='Create profile').click()
    assert response.value.ok
    expect(page.get_by_role('heading', name='Dashboard')).to_be_visible()
