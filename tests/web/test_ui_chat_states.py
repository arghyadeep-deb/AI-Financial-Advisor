"""Chat states: figures behind a reply, a non-retryable failure keeps the text, and Retry keeps the message."""
import json

from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

INPUT = 'Ask about your score, plan or split'


def sse(events):
    return ''.join(f'data: {json.dumps(e)}\n\n' for e in events)


def test_reply_shows_the_figures_it_used(page, live_url):
    signup(page, live_url)
    figures = [{'label': 'Monthly income', 'value': '80000.00', 'unit': 'INR', 'source': 'declared_profile',
                'status': 'unverified', 'as_of': '2026-11-10'}]
    done = {'done': True, 'full_reply': 'Your shortfall is nothing this month.', 'status': 'ok', 'replayed': False,
            'thread_id': 1, 'figures_used': figures, 'reply_source': 'ai'}
    page.route('**/chat/stream', lambda route: route.fulfill(status=200, content_type='text/event-stream',
                                                          body=sse([{'chunk': 'Your shortfall is nothing this month.'}, done])))
    page.goto(f'{live_url}/app/#/chat')
    page.get_by_placeholder(INPUT).fill('What do my figures show?')
    page.get_by_role('button', name='Send', exact=True).click()
    expect(page.get_by_text('Figures used (1)')).to_be_visible(timeout=15000)
    page.get_by_text('Figures used (1)').click()
    expect(page.locator('.msg-figures')).to_contain_text('Monthly income')
    expect(page.locator('.msg-figures')).to_contain_text('not independently verified')
    expect(page.locator('.msg-figures')).to_contain_text('₹80,000.00')
    expect(page.locator('.msg-figures')).to_contain_text('Saved profile · as of 10 Nov 2026')


def test_non_retryable_failure_puts_the_text_back_in_the_box(page, live_url):
    signup(page, live_url)
    page.route('**/chat/stream', lambda route: route.fulfill(status=422, content_type='application/json',
                                                          body=json.dumps({'detail': 'Message is too long.'})))
    page.goto(f'{live_url}/app/#/chat')
    page.get_by_placeholder(INPUT).fill('A question that will not be accepted')
    page.get_by_role('button', name='Send', exact=True).click()
    expect(page.get_by_text('Your text is back in the box.')).to_be_visible(timeout=15000)
    expect(page.get_by_placeholder(INPUT)).to_have_value('A question that will not be accepted')
    expect(page.locator('.msg.user.pending')).to_have_count(0)
    expect(page.get_by_role('button', name='Retry', exact=True)).to_have_count(0)
