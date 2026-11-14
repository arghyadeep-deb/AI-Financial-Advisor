"""Brief section 10: a created budget persists when the user leaves the plan and returns (in-app navigation, same session)."""
from playwright.sync_api import expect
from tests.web.test_ui import plan_add, live_url, signup  # noqa: F401


def test_created_budget_persists_after_leaving_and_returning(page, live_url):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'budget')
    form = page.get_by_role('form', name='New budget')
    form.get_by_label('Month').fill('2026-11')
    form.get_by_label('Allocation').fill('100')
    form.get_by_role('button', name='Create budget').click()
    expect(page.locator('.mn-disc-title', has_text='2026-11')).to_be_visible()
    # Leave the plan for the dashboard, then come back. A reload would drop the in-memory sign-in, so navigate in-app.
    page.evaluate("location.hash = '#/dashboard'")
    expect(page.get_by_role('heading', name='Dashboard', exact=True).first).to_be_visible()
    page.evaluate("location.hash = '#/planning'")
    expect(page.locator('.mn-disc-title', has_text='2026-11')).to_be_visible()
