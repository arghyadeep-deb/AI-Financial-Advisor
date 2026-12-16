import re
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import plan_add, live_url, tracker, signup, synthetic  # noqa: F401


def rec(page, text):
    """A record's title in the plan lists (the same words can also appear as a select option)."""
    return page.locator('.mn-disc-title').filter(has_text=re.compile('^' + re.escape(text) + '$'))


def saved_and_collapsed(page, detail):
    """A saved record is re-created from the server's answer, which closes its disclosure.
    Clicking the title before that happens toggles the old, still-open element, so wait for the real signal."""
    expect(detail).not_to_have_attribute('open', '')


def create_obligation(page, live_url):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'obligation')
    page.fill('#obligations-newlabel', 'Synthetic rent')
    page.fill('#obligations-newamount_paise', '123.45')
    page.fill('#obligations-newdue_date', '2026-11-20')
    page.fill('#obligations-newreason', 'Synthetic declaration')
    page.get_by_role('button', name='Create obligation', exact=True).click()
    expect(rec(page, 'Synthetic rent')).to_be_visible()


def test_create_edit_and_real_revision_conflict(page, live_url, tracker):
    create_obligation(page, live_url)
    rec(page, 'Synthetic rent').click()
    detail = page.locator('details').filter(has=rec(page, 'Synthetic rent')).first
    expect(detail.get_by_text('₹123.45', exact=True).first).to_be_visible()
    detail.get_by_label('Label', exact=True).fill('Changed rent')
    detail.get_by_label('Why are you changing this?').fill('Corrected declaration')
    detail.get_by_role('button', name='Save changes').click()
    rec(page, 'Changed rent').click()
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    row = page.request.get(live_url + '/obligations', headers=headers).json()[0]
    response = page.request.put(live_url + '/obligations/' + row['id'], headers=headers,
        data={'data': row['data'], 'expected_revision': 2, 'reason': 'Concurrent edit', 'idempotency_key': 'concurrent-obligation'})
    assert response.status == 200
    detail = page.locator('details').filter(has=rec(page, 'Changed rent')).first
    detail.get_by_label('Label', exact=True).fill('Keep my draft')
    detail.get_by_label('Why are you changing this?').fill('Draft edit')
    detail.get_by_role('button', name='Save changes').click()
    expect(detail.get_by_role('alert')).to_contain_text('your input is preserved')
    expect(detail.get_by_label('Label', exact=True)).to_have_value('Keep my draft')


def test_disabled_planning(page, live_url):
    signup(page, live_url)
    page.route('**/budgets', lambda route: route.fulfill(status=503, json={'detail': 'Disabled'}))
    page.get_by_role('link', name='Budget plan', exact=True).click()
    expect(page.get_by_text('Planning is not available yet.', exact=True)).to_be_visible()
    assert page.get_by_role('button', name='Create obligation').count() == 0


def test_planning_isolation(page, live_url, tracker):
    create_obligation(page, live_url)
    page.get_by_role('button', name='Log out', exact=True).click()
    expect(page.get_by_role('heading', name='Welcome back')).to_be_visible()
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    page.get_by_role('tab', name=re.compile('^Obligations')).click()
    expect(page.get_by_text('Add your first bill', exact=True)).to_be_visible()
    assert page.get_by_text('Synthetic rent').count() == 0


def test_budget_goal_debt_create_and_edit(page, live_url, tracker, synthetic):
    create_obligation(page, live_url)
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    obligation = page.request.get(live_url + '/obligations', headers=headers).json()[0]
    response = page.request.post(live_url + '/statement-accounts', headers=headers,
        data={'label': 'Synthetic funding', 'token': 'SYNTH_GOAL', 'account_type': 'synthetic_debit'})
    assert response.status == 201
    account = response.json()
    page.reload()  # accounts are read when the page opens
    cases = [
        ('budgets', 'budget', {'month': '2026-11', 'amount0': '100.01'}, '2026-11', 'month', '2026-12', '2026-12'),
        ('goals', 'goal', {'label': 'Synthetic goal', 'target_paise': '999.99', 'target_date': '2027-11-01',
                         'funding_account_id': account['id']}, 'Synthetic goal', 'label', 'Edited goal', 'Edited goal'),
        ('debts', 'debt', {'label': 'Synthetic debt', 'obligation_id': obligation['id'], 'principal_paise': '9999.99',
                         'minimum_payment_paise': '123.45', 'evidence_date': '2026-11-01'},
                         'Synthetic debt', 'label', 'Edited debt', 'Edited debt'),
    ]
    for kind, singular, values, title, edit_key, edit_value, edited_title in cases:
        plan_add(page, singular)
        for key, value in values.items():
            field = page.locator('#' + kind + '-new' + key)
            if field.evaluate('el => el.tagName') == 'SELECT':
                field.select_option(str(value))
            else:
                field.fill(value)
        if kind != 'budgets':  # Budget creation now records its reason automatically.
            page.locator('#' + kind + '-newreason').fill('Synthetic creation')
        page.get_by_role('button', name='Create ' + singular, exact=True).click()
        rec(page, title).click()
        detail = page.locator('details').filter(has=rec(page, title)).first
        if kind == 'budgets':
            expect(detail.get_by_text('₹100.01', exact=True).first).to_be_visible()
        if kind == 'debts':
            expect(detail.get_by_label('Yearly rate, in hundredths of a percent (blank if unknown)', exact=True)).to_have_value('')
        detail.locator('[id$="' + edit_key + '"]').fill(edit_value)
        detail.get_by_label('Why are you changing this?').fill('Synthetic correction')
        detail.get_by_role('button', name='Save changes').click()
        expect(rec(page, edited_title)).to_be_visible()


def test_planning_offline_preserves_draft_and_missing_amount_is_rejected(page, live_url):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'obligation')
    page.fill('#obligations-newlabel', 'Keep draft')
    page.fill('#obligations-newdue_date', '2026-11-20')
    page.fill('#obligations-newreason', 'Synthetic declaration')
    page.get_by_role('button', name='Create obligation', exact=True).click()
    expect(page.get_by_role('alert')).to_be_visible()
    page.fill('#obligations-newamount_paise', '123.45')
    page.route('**/obligations', lambda route: route.abort() if route.request.method == 'POST' else route.continue_())
    page.get_by_role('button', name='Create obligation', exact=True).click()
    expect(page.get_by_role('alert')).to_contain_text('Cannot reach the server')
    expect(page.locator('#obligations-newlabel')).to_have_value('Keep draft')


def test_save_preserves_other_drafts_and_lost_response_retry_is_idempotent(page, live_url, tracker):
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    plan_add(page, 'goal')
    page.fill('#goals-newlabel', 'Keep unsaved goal')
    plan_add(page, 'obligation')
    page.fill('#obligations-newlabel', 'Lost response bill')
    page.fill('#obligations-newamount_paise', '10001')
    page.fill('#obligations-newdue_date', '2026-11-20')
    page.fill('#obligations-newreason', 'Synthetic declaration')
    keys = []
    def lose_first_response(route):
        if route.request.method != 'POST':
            route.continue_()
            return
        keys.append(route.request.post_data_json['idempotency_key'])
        if len(keys) == 1:
            response = route.fetch()
            assert response.status == 201
            route.abort()
        else:
            route.continue_()
    page.route('**/obligations', lose_first_response)
    page.get_by_role('button', name='Create obligation', exact=True).click()
    expect(page.get_by_role('alert')).to_contain_text('Cannot reach the server')
    page.get_by_role('button', name='Create obligation', exact=True).click()
    expect(rec(page, 'Lost response bill')).to_be_visible()
    expect(page.locator('#goals-newlabel')).to_have_value('Keep unsaved goal')
    assert len(keys) == 2 and keys[0] == keys[1]
    rows = page.request.get(live_url + '/obligations', headers={'Authorization': 'Bearer ' + tracker['token']}).json()
    assert len(rows) == 1


def seed_budget(page, live_url, tracker, db_engine):
    from sqlalchemy.orm import Session
    from backend.models.models import User
    from backend.schemas import planning as p
    from backend.schemas.statements import ReportCreate
    from backend.services import planning_service as store, monthly_report_service as reports
    from tests.test_stage_d import write
    from tests.test_stage_c_security import seed_entry
    from backend.models.models import StatementAccount
    email = signup(page, live_url)
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    with Session(db_engine) as db:
        owner = db.query(User).filter_by(email=email).one()
        account = StatementAccount(id='synthetic-budget-account', user_id=owner.id, label='Synthetic', token='SYNTH_UNDO', account_type='synthetic_debit')
        db.add(account)
        db.commit()
        entry = seed_entry(db, owner, account, -550000, 'purchase')
        from backend.finance import ledger
        from backend.schemas.statements import Split
        ledger.split(db, owner.id, entry.id, Split(expected_revision=entry.revision, idempotency_key='split-budget', reason='Synthetic grocery', components=[{'category': 'purchase', 'amount_paise': -550000, 'budget_category': 'grocery'}]))
        row = store.write(db, owner.id, 'budget', write(p.BudgetWrite, {'month': '2026-01', 'lines': {'grocery': 500000}}))
        report = reports.create(db, owner.id, ReportCreate(month='2026-01', account_ids=[account.id], expected_vector=reports.vector(db, owner.id)))
    return email, row, report


def test_budget_undo_explanation_and_owner_isolation(page, live_url, tracker, db_engine, synthetic):
    email, row, report = seed_budget(page, live_url, tracker, db_engine)
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    page.get_by_role('link', name='Budget plan', exact=True).click()
    rec(page, '2026-01').first.click()
    detail = page.locator('details').filter(has=rec(page, '2026-01').first).first
    detail.get_by_label('Compare with a month').select_option(label='2026-01')
    detail.get_by_role('button', name='Compare with this month').click()
    expect(detail.get_by_text('Grocery: allocated ₹5,000.00, actual ₹5,500.00, overspend ₹500.00.', exact=True)).to_be_visible()
    detail.get_by_label('Allocation').fill('6000')
    detail.get_by_label('Why are you changing this?').fill('Synthetic edit')
    detail.get_by_role('button', name='Save changes').click()
    saved_and_collapsed(page, detail)
    rec(page, '2026-01').first.click()
    page.get_by_label('Reason for undo').fill('Restore prior allocation')
    page.get_by_role('button', name='Undo last budget edit').click()
    saved_and_collapsed(page, detail)
    rec(page, '2026-01').first.click()
    expect(page.get_by_label('Allocation').first).to_have_value('5,000')
    for revision, amount in [(1, 500000), (2, 600000), (3, 500000)]:
        saved = page.request.get(live_url + '/budgets/' + row['id'] + '?revision=' + str(revision), headers=headers)
        assert saved.status == 200 and saved.json()['data']['lines']['grocery'] == amount
    page.get_by_role('button', name='Log out', exact=True).click()
    expect(page.get_by_role('heading', name='Welcome back')).to_be_visible()
    signup(page, live_url)
    page.get_by_role('link', name='Budget plan', exact=True).click()
    expect(page.get_by_text('Add your first budget', exact=True)).to_be_visible()
    other_headers = {'Authorization': 'Bearer ' + tracker['token']}
    assert page.request.get(live_url + '/budgets/' + row['id'] + '?revision=1', headers=other_headers).status == 404
    assert page.request.get(live_url + '/monthly-reports/' + report['id'], headers=other_headers).status == 404


def open_budget(page):
    page.get_by_role('link', name='Budget plan', exact=True).click()
    rec(page, '2026-01').first.click()
    return page.locator('details').filter(has=rec(page, '2026-01').first).first


def edit_allocation(detail, amount):
    detail.get_by_label('Allocation').fill(amount)
    detail.get_by_label('Why are you changing this?').fill('Synthetic edit')
    detail.get_by_role('button', name='Save changes').click()


def server_lines(page, live_url, tracker, row_id):
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    data = page.request.get(live_url + '/budgets', headers=headers).json()[0]
    return data['revision'], data['data']['lines']['grocery']


def test_budget_save_is_not_visible_until_the_delayed_response_lands(page, live_url, tracker, db_engine, synthetic):
    """A slow save keeps the old row (still open, button busy) until the server answers; a click then toggles it, so tests must wait on the answer."""
    import threading
    _, row, _ = seed_budget(page, live_url, tracker, db_engine)
    gate = threading.Event()
    def slow(route):
        if route.request.method == 'PUT':
            gate.wait(10)
        route.continue_()
    page.route('**/budgets/*', slow)
    detail = open_budget(page)
    edit_allocation(detail, '6000')
    expect(detail.get_by_role('button', name='Saving…')).to_be_visible()
    expect(detail).to_have_attribute('open', '')
    gate.set()
    saved_and_collapsed(page, detail)
    assert server_lines(page, live_url, tracker, row['id']) == (2, 600000)
    rec(page, '2026-01').first.click()
    expect(page.get_by_label('Allocation').first).to_have_value('6,000')


def test_budget_undo_double_click_applies_once_and_stale_revision_is_refused(page, live_url, tracker, db_engine, synthetic):
    _, row, _ = seed_budget(page, live_url, tracker, db_engine)
    headers = {'Authorization': 'Bearer ' + tracker['token']}
    detail = open_budget(page)
    edit_allocation(detail, '6000')
    saved_and_collapsed(page, detail)
    rec(page, '2026-01').first.click()
    puts = []
    def count(route):
        if route.request.method == 'PUT':
            puts.append(route.request.post_data_json)
        route.continue_()
    page.route('**/budgets/*', count)
    page.get_by_label('Reason for undo').fill('Restore prior allocation')
    undo = page.get_by_role('button', name='Undo last budget edit')
    undo.dblclick()
    saved_and_collapsed(page, detail)
    assert server_lines(page, live_url, tracker, row['id']) == (3, 500000)
    assert 1 <= len(puts) <= 2 and len({p['idempotency_key'] for p in puts}) == 1
    # Another session saves while this screen still shows revision 3: the undo must be refused, never applied.
    rec(page, '2026-01').first.click()
    page.get_by_label('Reason for undo').fill('Stale undo')
    changed = page.request.put(live_url + '/budgets/' + row['id'], headers=headers, data={'data': {'month': '2026-01', 'lines': {'grocery': 700000}, 'archived': False}, 'expected_revision': 3, 'reason': 'Other session', 'idempotency_key': 'other-session-edit'})
    assert changed.status == 200
    page.get_by_role('button', name='Undo last budget edit').click()
    expect(page.get_by_role('alert').filter(has_text='Conflict')).to_be_visible()
    assert server_lines(page, live_url, tracker, row['id']) == (4, 700000)


def test_budget_request_in_flight_survives_tab_switch_and_navigation(page, live_url, tracker, db_engine, synthetic):
    import threading
    _, row, _ = seed_budget(page, live_url, tracker, db_engine)
    gate = threading.Event()
    def slow(route):
        if route.request.method == 'PUT':
            gate.wait(10)
        route.continue_()
    page.route('**/budgets/*', slow)
    detail = open_budget(page)
    edit_allocation(detail, '6000')
    expect(detail.get_by_role('button', name='Saving…')).to_be_visible()
    # Switching Plan tabs while the save is in flight must not drop it or the open form.
    page.get_by_role('tab', name=re.compile('^Obligations')).click()
    page.get_by_role('tab', name=re.compile('^Budgets')).click()
    expect(detail.get_by_label('Allocation')).to_have_value('6,000')
    # Navigating away and back while it is pending must not break the late answer.
    page.get_by_role('link', name='Dashboard', exact=True).click()
    gate.set()
    page.get_by_role('link', name='Budget plan', exact=True).click()
    expect(rec(page, '2026-01').first).to_be_visible()
    rec(page, '2026-01').first.click()
    detail = page.locator('details').filter(has=rec(page, '2026-01').first).first
    expect(detail.get_by_label('Allocation')).to_have_value('6,000')
    assert server_lines(page, live_url, tracker, row['id']) == (2, 600000)
    assert page.locator('[role=alert]').filter(has_text='Conflict').count() == 0
