"""Generic CSV import screen: optional balances, balance check, months covered, date order, and error wording. Synthetic previews."""
import json
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker, add_account, synthetic, write_csv  # noqa: F401


def preview(**over):
    body = {'headers': ['Date', 'Narration', 'Amount'], 'row_count': 2, 'error_count': 0, 'errors': [], 'warnings': [],
            'rows': [{'line': 2, 'posting_date': '2026-01-15', 'description': 'Synthetic salary', 'reference': None, 'amount_paise': 4500000},
                     {'line': 3, 'posting_date': '2026-02-20', 'description': 'Synthetic rent', 'reference': None, 'amount_paise': -1500000}],
            'opening_paise': 1000000, 'closing_paise': 4000000, 'difference_paise': 0, 'balance_check': 'verified',
            'date_order_ambiguous': False, 'months': ['2026-01', '2026-02'], 'start_date': '2026-01-15', 'end_date': '2026-02-20', 'ok': True}
    body.update(over)
    return body


def open_preview(page, live_url, synthetic, response=None, status=200, opening='', closing=''):
    sent = []

    def handler(route):
        sent.append(json.loads(route.request.post_data))
        route.fulfill(status=status, json=response if response is not None else preview())

    page.route('**/mapped-preview', handler)
    signup(page, live_url)
    add_account(page, live_url)
    page.set_input_files('#mp_file', write_csv(synthetic, 'x.csv', 'Date,Narration,Amount\n15/01/2026,Salary,45000.00\n'))
    if opening:
        page.fill('#mp_open', opening)
    if closing:
        page.fill('#mp_close', closing)
    page.get_by_role('button', name='Preview').click()
    return sent


def test_verified_balances_are_sent_exactly_and_months_are_listed(page, live_url, synthetic):
    sent = open_preview(page, live_url, synthetic, opening='10,000.00', closing='40,000')
    expect(page.get_by_text('Balances check out.')).to_be_visible()
    expect(page.get_by_text('January 2026, February 2026')).to_be_visible()
    expect(page.get_by_role('button', name='Import 2 rows for review')).to_be_enabled()
    assert sent[0]['opening_rupees'] == '10,000.00' and sent[0]['closing_rupees'] == '40,000'


def test_no_balances_means_unverified_and_none_are_sent(page, live_url, synthetic):
    sent = open_preview(page, live_url, synthetic, response=preview(balance_check='unverified', difference_paise=None, opening_paise=None, closing_paise=None))
    expect(page.get_by_text('No balances were entered, so the rows have not been checked')).to_be_visible()
    assert 'opening_rupees' not in sent[0] and 'closing_rupees' not in sent[0]


def test_mismatch_blocks_confirmation_and_states_the_difference(page, live_url, synthetic):
    open_preview(page, live_url, synthetic, opening='10,000', closing='40,000',
                 response=preview(balance_check='mismatch', difference_paise=5000, warnings=[{'line': 0, 'code': 'balance_mismatch'}]))
    expect(page.get_by_text('The balances do not match the rows.')).to_be_visible()
    expect(page.get_by_text('₹50.00 more than the closing balance')).to_be_visible()
    expect(page.get_by_text('cannot be imported until that is fixed')).to_be_visible()
    expect(page.get_by_role('button', name='Import 2 rows for review')).to_be_disabled()
    expect(page.get_by_text('balance_mismatch')).to_have_count(0)


def test_ambiguous_date_order_needs_confirmation(page, live_url, synthetic):
    open_preview(page, live_url, synthetic, response=preview(date_order_ambiguous=True))
    expect(page.get_by_text('Check the day and month order.')).to_be_visible()
    expect(page.get_by_text('The first row reads as 15 Jan 2026', exact=False)).to_be_visible()
    button = page.get_by_role('button', name='Import 2 rows for review')
    expect(button).to_be_disabled()
    page.get_by_label('The day and month order is correct').check()
    expect(button).to_be_enabled()


def test_one_balance_only_is_stopped_before_sending(page, live_url, synthetic):
    sent = open_preview(page, live_url, synthetic, opening='10,000')
    expect(page.get_by_text('Enter both the opening and the closing balance, or leave both empty.')).to_be_visible()
    assert sent == []


def test_badly_typed_balance_is_stopped_before_sending(page, live_url, synthetic):
    sent = open_preview(page, live_url, synthetic, opening='abc', closing='100')
    expect(page.get_by_text('One of the balances is not a valid amount.', exact=False)).to_be_visible()
    assert sent == []


def test_server_error_codes_get_plain_wording(page, live_url, synthetic):
    open_preview(page, live_url, synthetic, opening='1', closing='2', status=422,
                 response={'detail': {'code': 'invalid_balance', 'message': 'The file could not be read: invalid_balance'}})
    expect(page.get_by_text('One of the balances is not a valid amount.', exact=False)).to_be_visible()
    expect(page.get_by_text('The file could not be read: invalid_balance')).to_have_count(0)
    page.unroute('**/mapped-preview')
    page.route('**/mapped-preview', lambda r: r.fulfill(status=422, json={'detail': {'code': 'missing_balance', 'message': 'The file could not be read: missing_balance'}}))
    page.get_by_role('button', name='Preview').click()
    expect(page.get_by_text('Enter both the opening and the closing balance, or leave both empty.')).to_be_visible()


def test_invalid_amount_row_explains_negative_in_debit_credit_column(page, live_url, synthetic):
    open_preview(page, live_url, synthetic, response=preview(ok=False, row_count=0, rows=[], months=[], start_date=None, end_date=None,
                                                             errors=[{'line': 3, 'code': 'invalid_amount'}], error_count=1,
                                                             balance_check='unverified', difference_paise=None))
    expect(page.get_by_text('Fix these before importing')).to_be_visible()
    expect(page.get_by_text('negative in a debit or credit column', exact=False)).to_be_visible()
    assert page.get_by_role('button', name='Import').count() == 0
