"""W7 repairs: each test pins something seen in the screenshots. Synthetic data only."""
import json

import pytest
from playwright.sync_api import expect

from tests.web.test_ui import live_url, signup, save_profile, run_analysis, tracker, synthetic, add_account, write_csv  # noqa: F401
from tests.web.test_ui_mapped_import import preview
from tests.web.test_ui_monthly_budget import open_monthly
from tests.web.test_ui_snapshot import Env

BIG = 999999999999  # Rs 9,99,99,99,999.99

SPLIT_MONEY = r"""() => {
  const out = [], re = /[-−]?₹\s?[\d,]+(\.\d+)?/g, w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) {
    if (!n.parentElement || n.parentElement.closest('script,style,.sr-only')) continue;
    let m; while ((m = re.exec(n.textContent))) {
      const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
      const tops = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
      if (tops.size > 1) out.push(m[0]);
    }
  }
  return out;
}"""
NO_SCROLL = "() => document.documentElement.scrollWidth - window.innerWidth"


def sse(events):
    return ''.join('data: ' + json.dumps(e) + '\n\n' for e in events)


def test_resizing_across_the_desktop_breakpoint_keeps_an_unsaved_draft(page, live_url, tracker):
    from tests.web.test_ui import plan_add
    page.set_viewport_size({'width': 1280, 'height': 900})
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'obligation')
    page.fill('#obligations-newlabel', 'Draft that must survive')
    page.set_viewport_size({'width': 390, 'height': 800})
    page.wait_for_timeout(300)
    expect(page.locator('#obligations-newlabel')).to_have_value('Draft that must survive')
    page.set_viewport_size({'width': 1280, 'height': 900})
    page.wait_for_timeout(300)
    expect(page.locator('#obligations-newlabel')).to_have_value('Draft that must survive')


def test_chat_figures_with_very_large_amounts_do_not_break_inside_a_number_at_320(page, live_url, tracker):
    Env(page)
    figs = [{'label': 'Monthly income', 'value': '9999999999.99', 'unit': 'INR', 'source': 'declared_profile', 'status': 'unverified'},
            {'label': 'Monthly surplus', 'value': '-9999999999.99', 'unit': 'INR', 'source': 'observed_ledger', 'status': 'checked'}]
    page.route('**/threads', lambda r: r.fulfill(json=[{'id': 1, 'title': 'Figures'}]))
    page.route('**/threads/1/history', lambda r: r.fulfill(json={'messages': [
        {'role': 'user', 'content': 'Show figures'}, {'role': 'assistant', 'content': 'Here they are.', 'figures_used': figs, 'reply_source': 'ai'}]}))
    page.set_viewport_size({'width': 320, 'height': 900})
    signup(page, live_url)
    page.goto(f'{live_url}/app/#/chat')
    page.get_by_text('Figures used (2)').click()
    expect(page.locator('.msg-figures')).to_contain_text('₹9,99,99,99,999.99')
    assert page.evaluate(SPLIT_MONEY) == []
    assert page.evaluate(NO_SCROLL) <= 1


@pytest.mark.parametrize('width', [320, 1440])
def test_dashboard_headline_and_steps_keep_big_amounts_on_one_line(page, live_url, tracker, width):
    page.set_viewport_size({'width': width, 'height': 1000})
    signup(page, live_url)
    save_profile(page, income='9999999999.99', expenses='40000')
    run_analysis(page)
    expect(page.get_by_text('Estimated amount left each month')).to_be_visible()
    assert page.evaluate(SPLIT_MONEY) == []
    assert page.evaluate(NO_SCROLL) <= 1


def test_report_tabs_are_all_reachable_without_sideways_scrolling_at_320(page, live_url, tracker):
    page.set_viewport_size({'width': 320, 'height': 900})
    signup(page, live_url)
    save_profile(page)
    run_analysis(page)
    page.goto(f'{live_url}/app/#/reports')
    tabs = page.get_by_role('tablist', name='Report sections').get_by_role('tab')
    expect(tabs).to_have_count(5)
    for i in range(5):
        box = tabs.nth(i).bounding_box()
        assert box and box['x'] >= 0 and box['x'] + box['width'] <= 320, (i, box)


def test_report_text_does_not_show_internal_decision_codes(page, live_url, tracker):
    legacy = {'found': True, 'status': 'complete', 'stale': False, 'completed_at': '2026-11-10T09:00:00+00:00',
              'snapshot': {'available_contribution_paise': 500000, 'profile_revision': 1},
              'results': {'investment': {'key_advice': 'Allocation withheld: legacy asset classes are outside D05 scope; none assumed.'},
                          'simulation': {'projection': {'status': 'unavailable', 'reason': 'Public recommendations remain gated under D05.', 'missing_inputs': ['inflation_rate']}},
                          'summary': {'executive_summary': 'Summary.', 'key_numbers': {}}}}
    page.route('**/analysis/last', lambda route: route.fulfill(json=legacy))
    signup(page, live_url)
    save_profile(page)
    page.goto(f'{live_url}/app/#/reports')
    page.get_by_role('tab', name='Investment plan').click()
    expect(page.get_by_text('outside what this app covers', exact=False)).to_be_visible()
    page.get_by_role('tab', name='Growth outlook').click()
    expect(page.get_by_text('It would need: an inflation rate.')).to_be_visible()
    expect(page.locator('main')).not_to_contain_text('D05')


def test_monthly_budget_and_entries_show_every_column_on_a_phone(page, live_url, tracker):
    from tests.web.test_ui_monthly_budget import report
    budget = {'status': 'available', 'budget': {'data': {'month': '2026-01'}}, 'actual_paise': {},
              'lines': {'dining_out': {'allocated_paise': 300000, 'actual_paise': BIG, 'overspend_paise': BIG - 300000}}}
    page.set_viewport_size({'width': 320, 'height': 900})
    open_monthly(page, live_url, budget)
    page.route('**/monthly-reports/synthetic-report/transactions**', lambda r: r.fulfill(json={
        'report_id': 'synthetic-report', 'stale': False, 'total_sources': 1, 'next_offset': None,
        'metric': {'id': 'income_paise', 'value_paise': BIG, 'evidence_scope': 'complete_snapshot'},
        'sources': [{'entry_id': 'e1', 'posting_date': '2026-01-05', 'description': 'Synthetic salary', 'amount_paise': -BIG}]}))
    box = page.locator('section').filter(has=page.get_by_role('heading', name='Budget against actual'))
    expect(box).to_contain_text('Dining Out')
    expect(box).not_to_contain_text('dining_out')
    for label in ['Planned', 'Actual', 'Over plan']:
        expect(box.locator('td[data-label="' + label + '"]')).to_be_visible()
    cell = box.locator('td[data-label="Actual"]').bounding_box()
    assert cell['x'] + cell['width'] <= 320
    page.get_by_role('button', name='Show the entries behind this total').click()
    amount = page.locator('td[data-label="Amount"]')
    expect(amount).to_contain_text('−₹9,99,99,99,999.99')
    b = amount.bounding_box()
    assert b['x'] + b['width'] <= 320
    assert page.evaluate(SPLIT_MONEY) == []
    assert page.evaluate(NO_SCROLL) <= 1


def test_import_preview_has_no_sideways_scroll_at_320(page, live_url, tracker, synthetic):
    page.set_viewport_size({'width': 320, 'height': 900})
    page.route('**/mapped-preview', lambda r: r.fulfill(json=preview()))
    signup(page, live_url)
    add_account(page, live_url)
    page.set_input_files('#mp_file', write_csv(synthetic, 'x.csv', 'Date,Narration,Amount\n15/01/2026,Salary,45000.00\n'))
    page.get_by_role('button', name='Preview').click()
    expect(page.get_by_text('January 2026, February 2026')).to_be_visible()
    assert page.evaluate(NO_SCROLL) <= 1
    expect(page.locator('td[data-label="Amount"]').first).to_be_visible()


def test_portfolio_holding_detail_uses_plain_words(page, live_url, tracker):
    from tests.web.test_ui_portfolio import synthetic_valuation
    page.route('**/portfolio/valuation*', lambda route: route.fulfill(json=synthetic_valuation()))
    signup(page, live_url)
    page.goto(f'{live_url}/app/#/portfolio')
    page.get_by_text('SyntheticA • SYNTH_PF', exact=True).click()
    expect(page.get_by_text('still held', exact=False).first).to_be_visible()
    expect(page.locator('main')).not_to_contain_text('closed: false')


def test_score_scale_drops_the_crowded_100_label_on_very_narrow_screens(page, live_url, tracker):
    page.set_viewport_size({'width': 320, 'height': 900})
    signup(page, live_url)
    save_profile(page)
    run_analysis(page)
    labels = page.locator('main svg.ch-scale text.ch-hide-narrow')
    assert labels.count() >= 1
    expect(labels.first).to_be_hidden()
    page.set_viewport_size({'width': 1440, 'height': 900})
    expect(labels.first).to_be_visible()
