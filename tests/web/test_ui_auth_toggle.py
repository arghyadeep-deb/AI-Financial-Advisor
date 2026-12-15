"""Login/sign-up: the password visibility toggle is a real, labelled button that switches the field type."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401


def test_password_show_hide_toggle_switches_field_type(page, live_url):
    page.goto(f"{live_url}/app/#/login")
    pw = page.locator("input[name='password']")
    expect(pw).to_have_attribute("type", "password")
    toggle = page.get_by_role("button", name="Show password")
    toggle.click()
    expect(pw).to_have_attribute("type", "text")
    expect(page.get_by_role("button", name="Hide password")).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="Hide password").click()
    expect(pw).to_have_attribute("type", "password")
