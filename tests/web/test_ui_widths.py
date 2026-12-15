"""Brief section 16: no sideways page scroll at 320, 390, 768 and 1024 px on the landing, sign-in and dashboard screens."""
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

WIDTHS = [320, 390, 768, 1024]


def no_overflow(page):
    return page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")


@pytest.mark.parametrize("width", WIDTHS)
def test_landing_and_login_have_no_sideways_scroll(page, live_url, width):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(f"{live_url}/app/#/")
    expect(page.get_by_role("heading", name="Know what’s left after the essentials")).to_be_visible()
    assert no_overflow(page), f"landing overflows at {width}px"
    page.goto(f"{live_url}/app/#/login")
    expect(page.get_by_role("button", name="Log in")).to_be_visible()
    assert no_overflow(page), f"login overflows at {width}px"


@pytest.mark.parametrize("width", WIDTHS)
def test_dashboard_has_no_sideways_scroll(page, live_url, width):
    signup(page, live_url)
    page.set_viewport_size({"width": width, "height": 800})
    page.evaluate("location.hash = '#/dashboard'")
    expect(page.get_by_role("heading", name="Dashboard", exact=True).first).to_be_visible()
    assert no_overflow(page), f"dashboard overflows at {width}px"
