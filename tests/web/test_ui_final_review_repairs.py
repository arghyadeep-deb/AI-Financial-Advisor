from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_never_chosen_consent(page, live_url):
    signup(page, live_url)
    page.route('**/privacy/consents', lambda route: route.fulfill(json={
        'model_inference': False, 'tracing': False,
        'choices': {p: {'state': 'never_chosen', 'granted': None} for p in ('model_inference', 'tracing')},
    }))
    page.goto(live_url + '/app/#/settings')
    expect(page.get_by_text('Current choice: Not recorded')).to_have_count(2)
