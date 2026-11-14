"""Every main page fits a phone width without sideways scrolling (brief section 16)."""
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

ROUTES = ['dashboard', 'health', 'portfolio', 'planning', 'reports', 'stocks', 'credit', 'chat', 'reminders', 'settings', 'profile']


@pytest.mark.parametrize('width', [320, 390])
def test_every_main_page_has_no_sideways_scroll(page, live_url, width):
    signup(page, live_url)
    page.set_viewport_size({'width': width, 'height': 800})
    for route in ROUTES:
        page.evaluate(f"location.hash = '#/{route}'")
        page.wait_for_timeout(700)
        overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f'{route} overflows by {overflow}px at {width}px'
