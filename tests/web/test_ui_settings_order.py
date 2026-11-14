"""Brief section 15: Settings groups Appearance first, sets the theme choice, and keeps destructive actions last."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_settings_appearance_first_and_destructive_last(page, live_url):
    signup(page, live_url)
    page.evaluate("location.hash = '#/settings'")
    expect(page.get_by_role('heading', name='Settings', exact=True).first).to_be_visible()
    cards = page.locator('.set-grid > *')
    expect(cards.first).to_contain_text('Appearance')
    expect(cards.last).to_contain_text('Delete your account')


def test_settings_theme_choice_sets_and_remembers_light(page, live_url):
    signup(page, live_url)
    page.evaluate("location.hash = '#/settings'")
    page.locator('fieldset.ui-theme-choice').get_by_label('Light').check()
    expect(page.locator('html')).to_have_attribute('data-theme', 'light')
    assert page.evaluate("localStorage.getItem('theme')") == 'light'
    page.locator('fieldset.ui-theme-choice').get_by_label('System').check()
    assert page.evaluate("localStorage.getItem('theme')") is None
