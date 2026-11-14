from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_new_account_portfolio_has_no_console_errors(page, live_url):
    signup(page, live_url)
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.evaluate("location.hash = '#/portfolio'")
    expect(page.get_by_text('No holdings recorded yet.', exact=True)).to_be_visible()
    page.wait_for_timeout(500)
    assert not errors, errors
