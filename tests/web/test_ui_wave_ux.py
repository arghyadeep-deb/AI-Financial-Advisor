from playwright.sync_api import expect
from tests.web.test_ui import plan_add, live_url, signup  # noqa: F401


def test_budget_creation_uses_friendly_categories(page, live_url):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'budget')
    form = page.get_by_role('form', name='New budget')
    expect(form.get_by_label('Budget category')).to_have_value('groceries')
    expect(form.get_by_label('Budget category').locator('option:checked')).to_have_text('Groceries')
    assert form.get_by_label('Archived').count() == 0
    assert form.get_by_label('Why are you changing this?').count() == 0
    form.get_by_label('Month').fill('2026-11')
    form.get_by_label('Allocation').fill('100')
    form.get_by_role('button', name='Create budget').click()
    expect(page.locator('.mn-disc-title', has_text='2026-11')).to_be_visible()


def test_mobile_header_keeps_login_visible(page, live_url):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(live_url + '/app/#/signup')
    expect(page.locator('header').get_by_role('link', name='Log in')).to_be_visible()


def test_navigation_prioritises_core_and_reveals_other_areas(page, live_url):
    signup(page, live_url)
    nav = page.get_by_role('navigation', name='Main')
    expect(nav.get_by_role('link', name='Dashboard')).to_be_visible()
    expect(nav.get_by_role('link', name='Budget plan', exact=True)).to_be_visible()
    expect(nav.get_by_role('link', name='Household')).to_be_hidden()
    nav.get_by_text('More areas', exact=True).click()
    expect(nav.get_by_role('link', name='Household')).to_be_visible()


def test_shell_describes_rules_without_claiming_ai_is_available(page, live_url):
    signup(page, live_url)
    expect(page.get_by_text('Fixed rules calculate results; optional AI may explain them.')).to_be_visible()
