from pathlib import Path
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import plan_add, live_url, signup, synthetic, tracker, add_account  # noqa: F401


def capture(page, name):
    errors = page._issue17_errors
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_timeout(400)
    shots = Path('design/v2/shots-issues')
    shots.mkdir(parents=True, exist_ok=True)
    for width in (1440, 390):
        page.set_viewport_size({'width': width, 'height': 900 if width == 1440 else 844})
        for theme in ('light', 'dark'):
            page.evaluate('(theme) => document.documentElement.setAttribute("data-theme", theme)', theme)
            page.screenshot(path=str(shots / f'issue17-{name}-{width}-{theme}-after.png'), full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
            assert not errors


@pytest.fixture
def imported(page, live_url, db_engine, synthetic):
    from sqlalchemy.orm import Session
    from backend.workers import statements as worker
    page._issue17_errors = []
    page.on('pageerror', lambda error: page._issue17_errors.append(str(error)))
    page.on('console', lambda msg: page._issue17_errors.append(msg.text) if msg.type == 'error' else None)
    signup(page, live_url)
    add_account(page, live_url)
    page.set_input_files('#up_file', str(Path('tests/fixtures/statements/supported.csv').resolve()))
    page.get_by_role('button', name='Upload', exact=True).click()
    expect(page.get_by_text('Waiting to be read')).to_be_visible()
    with Session(db_engine) as db:
        worker.run_once(db)
    page.get_by_role('button', name='Refresh status').click()
    expect(page.get_by_role('button', name='Confirm import')).to_be_visible()


def test_populated_transactions_no_mobile_overflow_or_console_errors(page, imported):
    expect(page.get_by_role('table', name='Rows to review')).to_be_visible()
    capture(page, 'transactions')


def test_populated_budgets_no_mobile_overflow_or_console_errors(page, imported, live_url):
    page.goto(live_url + '/app/#/planning')
    plan_add(page, 'budget')
    page.fill('#budgets-newmonth', '2026-01')
    page.fill('#budgets-newamount0', '100.01')
    page.get_by_role('button', name='Create budget', exact=True).click()
    page.locator('.mn-disc-title', has_text='2026-01').click()
    expect(page.get_by_text('₹100.01', exact=True).first).to_be_visible()
    capture(page, 'budgets')


def test_populated_reports_no_mobile_overflow_or_console_errors(page, imported, live_url):
    page.get_by_role('button', name='Confirm import').click()
    expect(page.get_by_text('Imported', exact=True)).to_be_visible()
    page.goto(live_url + '/app/#/monthly')
    page.fill('#mr_month', '2026-01')
    page.get_by_role('button', name='Create report').click()
    expect(page.get_by_role('cell', name='Synthetic salary')).to_be_visible()
    capture(page, 'reports')

