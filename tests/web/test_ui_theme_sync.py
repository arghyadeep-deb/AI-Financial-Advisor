"""Theme controls stay in step: a change in the sidebar shows in Settings and back, without a reload."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_sidebar_toggle_and_settings_agree(page, live_url):
    signup(page, live_url)
    page.emulate_media(color_scheme='light')
    page.locator('.ui-side').get_by_role('button', name='Switch to dark mode').click()
    expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
    page.evaluate("location.hash = '#/settings'")
    expect(page.locator('fieldset.ui-theme-choice').get_by_label('Dark')).to_be_checked()
    page.locator('fieldset.ui-theme-choice').get_by_label('Light').check()
    expect(page.locator('html')).to_have_attribute('data-theme', 'light')
    # Back on the dashboard, the sidebar label follows the Settings choice.
    page.evaluate("location.hash = '#/dashboard'")
    expect(page.locator('.ui-side').get_by_role('button', name='Switch to dark mode')).to_be_visible()
