"""QA: the monthly report shows spending, debt payments (EMIs) and cash remaining as separate lines. Synthetic bodies."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker  # noqa: F401


def open_report(page, live_url, metrics):
    report = {'id': 'synthetic-report', 'month': '2026-11', 'stale': False, 'snapshot': {
        'selected_scope_complete': True, 'coverage': {}, 'sources': [], 'metrics': metrics,
        'budget': {'status': 'unavailable', 'actual_paise': {}, 'budget': None}}}
    signup(page, live_url)
    page.route('**/statement-formats', lambda r: r.fulfill(json={'enabled': True}))
    page.route('**/statement-accounts', lambda r: r.fulfill(json=[{'id': 'a1', 'label': 'Synthetic account'}]))
    page.route('**/statement-accounts/vector', lambda r: r.fulfill(json={}))
    page.route('**/monthly-reports', lambda r: r.fulfill(json=[report]))
    page.goto(f'{live_url}/app/#/monthly')
    return page.get_by_role('table', name='Totals for 2026-11')


def test_emi_is_a_separate_line_and_counts_against_cash_left(page, live_url, tracker):
    totals = open_report(page, live_url, {
        'income_paise': 6000000, 'spending_paise': 3500000, 'debt_payment_paise': 500000,
        'cash_remaining_paise': 2000000, 'recognized_surplus_paise': 2500000, 'shortfall_paise': 0,
        'principal_paise': 0, 'unsplit_debt_paise': 500000, 'classification_complete': True})
    expect(totals).to_contain_text('Spending')
    expect(totals).to_contain_text('Debt payments (EMIs)')
    expect(totals.get_by_role('row', name='Cash remaining')).to_contain_text('20,000')
    expect(totals).not_to_contain_text('25,000')
    expect(page.get_by_text('Total money out:')).to_contain_text('40,000')
    assert not tracker['errors'], tracker['errors']


def test_older_report_without_new_keys_derives_cash_left(page, live_url):
    totals = open_report(page, live_url, {
        'income_paise': 6000000, 'spending_paise': 3500000, 'recognized_surplus_paise': 2500000, 'shortfall_paise': 0,
        'principal_paise': 0, 'unsplit_debt_paise': 500000, 'classification_complete': True})
    expect(totals.get_by_role('row', name='Debt payments (EMIs)')).to_contain_text('5,000')
    expect(totals.get_by_role('row', name='Cash remaining')).to_contain_text('20,000')
