"""Forgot password while reset email is off: the page promises no email and offers support instead (tester report B1)."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401


def test_forgot_password_with_email_off_promises_no_email_and_sends_nothing(page, live_url):
    requests = []
    page.on('request', lambda r: requests.append(r.url) if '/auth/password-reset/request' in r.url else None)
    page.goto(f'{live_url}/app/#/forgot')
    expect(page.get_by_text('Email reset is not switched on yet.', exact=False).first).to_be_visible()
    expect(page.get_by_text('We will send a link to choose a new password.')).to_have_count(0)
    button = page.get_by_role('button', name='Email support to reset')
    expect(button).to_be_visible()
    expect(page.get_by_role('button', name='Send reset link')).to_have_count(0)

    button.click()
    expect(page.get_by_text('Enter your email.')).to_be_visible()

    page.fill('#reset_email', 'person@example.com')
    button.click()
    expect(page.get_by_text('Your email app should open with a message to', exact=False)).to_be_visible()
    expect(page.get_by_text('If an account exists for that email, we have sent it a link', exact=False)).to_have_count(0)
    expect(page.get_by_role('button', name='Open the message again')).to_be_visible()
    assert requests == []
