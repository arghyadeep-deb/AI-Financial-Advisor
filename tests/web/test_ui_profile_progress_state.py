"""Profile progress state: a missing progress endpoint must show a plain message, never 'Not Found'."""
import json

from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_missing_progress_endpoint_shows_plain_message_not_not_found(page, live_url):
    signup(page, live_url)
    page.wait_for_timeout(1000)
    # Reloading would drop the in-memory sign-in token, so move between screens inside the app instead.
    page.route("**/profile/onboarding", lambda route: route.fulfill(
        status=404, content_type="application/json",
        body=json.dumps({"detail": "Not Found", "code": "not_found", "message": "Not Found"})))
    page.evaluate("location.hash = '#/dashboard'")
    page.evaluate("location.hash = '#/profile'")
    expect(page.get_by_text("Progress tracking is not available on this server yet.")).to_be_visible()
    expect(page.get_by_text("Not Found", exact=True)).to_have_count(0)
