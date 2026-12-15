"""Plan shows an overview above the editors: empty first, then the declared counts."""
from playwright.sync_api import expect
from tests.web.test_ui import plan_add, live_url, signup  # noqa: F401


def test_plan_overview_empty_then_counts_a_budget(page, live_url):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    expect(page.get_by_text('Nothing is declared yet.')).to_be_visible()
    plan_add(page, 'budget')
    form = page.get_by_role('form', name='New budget')
    form.get_by_label('Month').fill('2026-11')
    form.get_by_label('Allocation').fill('100')
    form.get_by_role('button', name='Create budget').click()
    expect(page.locator('.mn-disc-title', has_text='2026-11')).to_be_visible()
    overview = page.locator('.pl-summary')
    expect(overview).to_contain_text('Budgets')
    expect(overview).not_to_contain_text('Nothing is declared yet.')
    expect(overview).to_contain_text('This plan is for your records.')
