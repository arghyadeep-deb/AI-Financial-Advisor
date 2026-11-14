"""A stalled advisor reply times out: the message is kept, the page says so, and Retry is offered."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_stalled_reply_times_out_and_keeps_the_message(page, live_url):
    page.add_init_script("window.__CHAT_TIMEOUT_MS = 1500")
    signup(page, live_url)
    # The stream never answers; the client must give up on its own.
    page.route('**/chat/stream', lambda route: None)
    page.goto(f'{live_url}/app/#/chat')
    page.get_by_placeholder('Ask about your score, plan or split').fill('How is my score worked out?')
    page.get_by_role('button', name='Send', exact=True).click()
    expect(page.get_by_text('The advisor took too long to answer. Your message was kept; press Retry.')).to_be_visible(timeout=15000)
    expect(page.get_by_role('button', name='Retry', exact=True)).to_be_visible()
    expect(page.locator('.msg.user.pending')).to_contain_text('How is my score worked out?')
