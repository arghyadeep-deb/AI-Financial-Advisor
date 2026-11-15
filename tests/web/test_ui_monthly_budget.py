"""T219/T213 UI: a frozen report shows its fixed-rules narrative and planned-against-actual spending. Synthetic response bodies."""
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker  # noqa: F401


def report(budget):
    return {'id': 'synthetic-report', 'month': '2026-01', 'stale': False, 'snapshot': {
        'selected_scope_complete': True, 'coverage': {}, 'sources': [],
        'metrics': {'income_paise': 4500000, 'spending_paise': 5500000, 'recognized_surplus_paise': -1000000,
                    'shortfall_paise': 1000000, 'classification_complete': True},
        'narrative': 'Observed account activity; affordability requires verified future commitments and liquidity.',
        'narrative_status': 'deterministic', 'budget': budget}}


def open_monthly(page, live_url, budget):
    signup(page, live_url)
    page.route('**/statement-formats', lambda r: r.fulfill(json={'enabled': True}))
    page.route('**/statement-accounts', lambda r: r.fulfill(json=[{'id': 'a1', 'label': 'Synthetic account'}]))
    page.route('**/statement-accounts/vector', lambda r: r.fulfill(json={}))
    page.route('**/monthly-reports', lambda r: r.fulfill(json=[report(budget)]))
    page.goto(f'{live_url}/app/#/monthly')


def test_budget_against_actual_and_fixed_rules_narrative(page, live_url, tracker):
    budget = {'status': 'available', 'budget': {'data': {'month': '2026-01'}}, 'actual_paise': {'grocery': 550000},
              'lines': {'grocery': {'allocated_paise': 500000, 'actual_paise': 550000, 'overspend_paise': 50000}}}
    open_monthly(page, live_url, budget)
    section = page.locator('section').filter(has=page.get_by_role('heading', name='Budget against actual'))
    expect(section).to_contain_text('Grocery')
    expect(section).to_contain_text('₹5,000.00')
    expect(section).to_contain_text('₹5,500.00')
    expect(section).to_contain_text('₹500.00')
    expect(section).to_contain_text('Spending went over plan in some categories.')
    expect(page.get_by_text('Written by fixed rules, not by an AI.')).to_be_visible()
    assert not tracker['errors'], tracker['errors']


def test_no_budget_says_nothing_to_compare(page, live_url):
    open_monthly(page, live_url, {'status': 'unavailable', 'actual_paise': {}, 'budget': None})
    expect(page.get_by_text('No budget was saved for this month', exact=False)).to_be_visible()


def test_metric_evidence_drilldown_pages(page, live_url, tracker):
    calls = []

    def evidence(route):
        calls.append(route.request.url)
        first = 'offset=0' in route.request.url
        route.fulfill(json={'report_id': 'synthetic-report', 'stale': False, 'total_sources': 2,
            'next_offset': 100 if first else None,
            'metric': {'id': 'income_paise', 'value_paise': 4500000, 'evidence_scope': 'complete_snapshot'},
            'sources': [{'entry_id': 'e1' if first else 'e2', 'posting_date': '2026-01-05',
                         'description': 'Synthetic salary one' if first else 'Synthetic salary two', 'amount_paise': 2250000}]})

    open_monthly(page, live_url, {'status': 'unavailable', 'actual_paise': {}, 'budget': None})
    page.route('**/monthly-reports/synthetic-report/transactions**', evidence)
    page.get_by_role('button', name='Show the entries behind this total').click()
    expect(page.get_by_text('Synthetic salary one')).to_be_visible()
    expect(page.get_by_text('the list is not a spending total on its own', exact=False)).to_be_visible()
    page.get_by_role('button', name='Show more').click()
    expect(page.get_by_text('Synthetic salary two')).to_be_visible()
    assert 'metric=income_paise' in calls[0] and 'offset=100' in calls[1], calls
    assert not tracker['errors'], tracker['errors']
