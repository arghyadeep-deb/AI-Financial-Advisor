"""Signup: adult self-declaration gate (recorded server-side as unverified) and statement-review categories."""
import json
import uuid
from pathlib import Path
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker, synthetic, PASSWORD  # noqa: F401


def test_signup_requires_the_adult_confirmation_and_sends_nothing_without_it(page, live_url):
    sent = []
    page.on('request', lambda r: sent.append(json.loads(r.post_data or '{}')) if r.url.endswith('/auth/signup') else None)
    page.goto(f'{live_url}/app/#/signup')
    page.fill('#full_name', 'Test User')
    page.fill('#email', f'u{uuid.uuid4().hex[:8]}@example.com')
    page.fill('#password', PASSWORD)
    box = page.get_by_label('I confirm I am 18 or older')
    expect(box).not_to_be_checked()
    expect(page.get_by_text('We record this as your own statement, with the date. We do not check it.', exact=False)).to_be_visible()
    page.click('button[type=submit]')
    expect(page.get_by_text('Tick the box to confirm you are 18 or older.')).to_be_visible()
    assert sent == []
    box.check()
    page.click('button[type=submit]')
    expect(page.get_by_role('heading', name='Your profile')).to_be_visible()
    assert len(sent) == 1
    assert sent[0]['adult_confirmed'] is True
    assert set(sent[0]) == {'email', 'password', 'full_name', 'adult_confirmed'}


def test_signup_does_not_ask_for_terms_acceptance(page, live_url):
    page.goto(f'{live_url}/app/#/signup')
    expect(page.get_by_role('checkbox')).to_have_count(1)
    expect(page.get_by_label('I confirm I am 18 or older')).to_be_visible()


def test_login_has_no_adult_checkbox(page, live_url):
    page.goto(f'{live_url}/app/#/login')
    expect(page.get_by_role('checkbox')).to_have_count(0)


def test_review_lets_the_person_change_a_row_category_and_it_is_saved(page, live_url, tracker, synthetic, db_engine):
    from sqlalchemy.orm import Session
    from backend.workers import statements as worker
    signup(page, live_url)
    page.goto(f'{live_url}/app/#/statements')
    expect(page.get_by_role('heading', name='Statements')).to_be_visible()
    page.fill('#acct_label', 'Sample account')
    page.fill('#acct_token', 'SYNTH_A')
    page.get_by_role('button', name='Add account').click()
    page.set_input_files('#up_file', str(Path('tests/fixtures/statements/supported.csv').resolve()))
    page.get_by_role('button', name='Upload', exact=True).click()
    expect(page.get_by_text('Waiting to be read')).to_be_visible()
    with Session(db_engine) as db:
        worker.run_once(db)
    page.get_by_role('button', name='Refresh status').click()
    expect(page.get_by_text('Needs your review')).to_be_visible()
    money_in = page.locator('tr', has_text='Synthetic salary').get_by_label('Category for row', exact=False)
    expect(money_in).to_have_value('income')
    options = money_in.locator('option').all_inner_texts()
    assert 'Reimbursement' in options and 'Purchase' not in options          # money in never offers money-out categories
    money_out = page.locator('tr', has_text='Synthetic expenses').get_by_label('Category for row', exact=False)
    assert 'Purchase' in money_out.locator('option').all_inner_texts() and 'Income' not in money_out.locator('option').all_inner_texts()
    money_in.select_option('reimbursement')
    page.get_by_role('button', name='Confirm import').click()
    expect(page.get_by_text('Imported', exact=True)).to_be_visible()
    entries = page.request.get(live_url + '/ledger', headers={'Authorization': 'Bearer ' + tracker['token']}).json()
    by_amount = {e['amount_paise']: e['components'][0]['category'] for e in entries}
    assert by_amount == {4500000: 'reimbursement', -5500000: 'purchase'}, by_amount
    assert not tracker['errors'], tracker['errors']
