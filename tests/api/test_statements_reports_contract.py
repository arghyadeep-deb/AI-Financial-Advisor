"""Statements/report API acceptance, using fictional fixtures and isolated storage."""
import csv
import io
import json
from uuid import uuid4

import pytest

from backend.core.config import config
from backend.models.models import LedgerCorrection, StatementRow
from backend.services import statement_service
from backend.workers import queue
from tests.test_stage_c_platform import auth
from tests.test_stage_c_statements import load, op, synthetic_config


def account(client, headers, token='SYNTH_A'):
    result = client.post('/statement-accounts', headers=headers,
                         json={'label': 'Fictional account', 'token': token})
    assert result.status_code == 201, result.text
    return result.json()


def upload(client, headers, identity, content=None):
    response = client.post(f'/statement-accounts/{identity}/uploads',
                           headers={**headers, 'Content-Type': 'text/csv'},
                           content=load() if content is None else content)
    assert response.status_code == 202, response.text
    return response.json()


def process(client, headers, job):
    # The actual isolated parser runs in the worker; no parser/model is mocked.
    with client.session_factory() as db:
        claim = queue.claim(db, kind='statement')
        assert claim is not None
        statement_service.process_claimed(db, *claim)
    return client.get(f"/statement-imports/{job['id']}", headers=headers).json()


def review(client, headers, job):
    rows = []
    digest = None
    while True:
        response = client.get(f"/statement-imports/{job['id']}/rows",
                              headers=headers, params={'offset': len(rows), 'limit': 100})
        assert response.status_code == 200, response.text
        page = response.json()
        if not page:
            break
        digest = digest or page[0].get('review_digest')
        assert all(row.get('review_digest') == digest for row in page)
        rows.extend(page)
    return {'reviewed_row_ids': [row['id'] for row in rows], 'review_digest': digest}


def confirm(client, headers, job, **extra):
    request = op(job['revision'], **review(client, headers, job), **extra)
    response = client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=request)
    assert response.status_code == 200, response.text
    return response.json(), request


def report(client, headers, identities, month='2026-01', **extra):
    vector = client.get('/statement-accounts/vector', headers=headers).json()
    response = client.post('/monthly-reports', headers=headers,
                           json={'month': month, 'account_ids': identities, 'expected_vector': vector, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def csv_rows(client, headers, identity):
    response = client.get(f'/monthly-reports/{identity}/export.csv', headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers['cache-control'] == 'no-store'
    return response, list(csv.DictReader(io.StringIO(response.text)))


def test_upload_review_correction_report_export_end_to_end(client):
    headers = auth(client, 'ledger-contract@example.com')
    acct = account(client, headers)
    job = upload(client, headers, acct['id'])
    assert job['state'] == 'queued' and job['allowed_actions'] == ['cancel']
    assert report(client, headers, [acct['id']])['snapshot']['sources'] == []
    job = process(client, headers, job)
    assert job['state'] == 'needs_review' and 'resume' in job['allowed_actions']
    rows = client.get(f"/statement-imports/{job['id']}/rows", headers=headers).json()
    expense = next(row for row in rows if row['amount_paise'] < 0)
    completed, _ = confirm(client, headers, job,
                           decisions=[{'row_id': expense['id'], 'category': 'interest'}])
    assert completed['state'] == 'completed' and completed['allowed_actions'] == ['reverse']
    view = report(client, headers, [acct['id']])
    facts = view['snapshot']['metrics']
    assert (facts['income_paise'], facts['spending_paise'], facts['shortfall_paise'],
            facts['eligible_contribution_paise']) == (4500000, 5500000, 1000000, 0)
    assert view['snapshot']['selected_scope_complete'] is True
    assert view['snapshot']['household_coverage'] == 'undeclared_inventory'
    sources = client.get(f"/monthly-reports/{view['id']}/transactions?category=interest", headers=headers).json()['sources']
    assert len(sources) == 1 and sources[0]['evidence'] == [{'import_id': job['id'], 'row_id': expense['id']}]
    exported, data = csv_rows(client, headers, view['id'])
    assert {row['entry_id'] for row in data if row['row_type'] == 'source'} == {
        source['entry_id'] for source in view['snapshot']['sources']}
    metrics = {row['metric']: row['value'] for row in data if row['row_type'] == 'metric'}
    assert metrics['spending_paise'] == '5500000' and metrics['eligible_contribution_paise'] == '0'
    source = next(row for row in data if row['row_type'] == 'source' and row['amount_paise'] == '-5500000')
    assert json.loads(source['details_json'])['components'][0]['category'] == 'interest'
    assert client.get(f"/monthly-reports/{view['id']}/export?format=csv", headers=headers).text == exported.text


def test_101_rows_require_complete_review_before_confirmation(client):
    headers = auth(client, 'ledger-101@example.com')
    acct = account(client, headers)
    content = ('SYNTHETIC-INR-v1,SYNTH_A,2026-01-01,2026-01-31,20000.00,10000.00\n'
               'date,description,reference,signed_rupees,category\n'
               '2026-01-02,Synthetic salary,SAL-1,45000.00,income\n'
               + ''.join(f'2026-01-05,Expense {i},EXP-{i},-550.00,purchase\n' for i in range(100))).encode()
    job = process(client, headers, upload(client, headers, acct['id'], content))
    path = f"/statement-imports/{job['id']}/rows"
    first = client.get(path, headers=headers).json()
    assert len(first) == 100
    # The old one-page client must never publish the unseen final row.
    partial = op(job['revision'], decisions=[{'row_id': r['id'], 'category': r['category']} for r in first])
    response = client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=partial)
    assert response.status_code == 409, response.text
    assert 'review' in response.json()['message'].lower()
    assert report(client, headers, [acct['id']])['snapshot']['sources'] == []
    assert client.get(f"/statement-imports/{job['id']}", headers=headers).json()['revision'] == job['revision']
    partial.update(reviewed_row_ids=[r['id'] for r in first], review_digest=first[0]['review_digest'])
    assert client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=partial).status_code == 409
    last = client.get(path, headers=headers, params={'offset': 100, 'limit': 1}).json()
    assert len(last) == 1 and last[0]['id'] not in partial['reviewed_row_ids']
    assert last[0]['review_digest'] == first[0]['review_digest']
    assert client.get(path, headers=headers, params={'offset': 101, 'limit': 1}).json() == []
    assert len(client.get(path, headers=headers, params={'limit': 101}).json()) == 101
    for params in ({'offset': -1}, {'limit': 0}, {'limit': 1001}):
        assert client.get(path, headers=headers, params=params).status_code == 422
    partial['reviewed_row_ids'].append(last[0]['id'])
    completed = client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=partial)
    assert completed.status_code == 200, completed.text
    assert client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=partial).json() == completed.json()
    snapshot = report(client, headers, [acct['id']])['snapshot']
    assert {e['row_id'] for s in snapshot['sources'] for e in s['evidence']} == set(partial['reviewed_row_ids'])
    assert len(snapshot['sources']) == 101
    assert snapshot['metrics']['income_paise'] == 4500000
    assert snapshot['metrics']['spending_paise'] == 5500000


@pytest.mark.parametrize('change', ['added', 'removed', 'replaced', 'changed'])
def test_confirmation_refuses_changed_rows_since_review(client, change):
    headers = auth(client, 'ledger-review-change@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id']))
    request = op(job['revision'], **review(client, headers, job))
    with client.session_factory() as db:
        row = db.query(StatementRow).filter_by(import_id=job['id']).order_by(StatementRow.ordinal).first()
        if change == 'added':
            db.add(StatementRow(id='added-row', user_id=row.user_id, import_id=row.import_id,
                               ordinal=1000, posting_date=row.posting_date, amount_paise=-1,
                               description='Extra row', reference='EXTRA', category='purchase'))
        elif change == 'removed':
            db.delete(row)
        else:
            # Staged facts are update-immutable. Simulate replacement extraction
            # in the isolated fixture without disabling the database safeguards.
            values = {key: getattr(row, key) for key in ('id', 'user_id', 'import_id', 'ordinal',
                      'posting_date', 'amount_paise', 'description', 'reference', 'category')}
            db.delete(row)
            db.flush()
            if change == 'replaced':
                values['id'] = 'replacement-row'
            else:
                values['description'] = 'Changed after review'
            db.add(StatementRow(**values))
        db.commit()
    response = client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=request)
    assert response.status_code == 409, response.text
    assert 'review' in response.json()['message'].lower()
    assert report(client, headers, [acct['id']])['snapshot']['sources'] == []
    assert client.get(f"/statement-imports/{job['id']}", headers=headers).json()['revision'] == job['revision']


def test_duplicate_and_overlapping_imports_never_double_count_api(client):
    headers = auth(client, 'ledger-dedupe@example.com')
    acct = account(client, headers)
    first = upload(client, headers, acct['id'])
    assert upload(client, headers, acct['id'])['id'] == first['id']
    first = process(client, headers, first)
    completed, request = confirm(client, headers, first)
    assert client.post(f"/statement-imports/{first['id']}/resume", headers=headers, json=request).json() == completed
    assert upload(client, headers, acct['id'])['id'] == first['id']
    overlapping = process(client, headers, upload(client, headers, acct['id'], load('overlap.csv')))
    confirm(client, headers, overlapping)
    january = report(client, headers, [acct['id']])
    assert len(january['snapshot']['sources']) == 2
    assert all(len(source['evidence']) == 2 for source in january['snapshot']['sources'])
    assert january['snapshot']['metrics']['income_paise'] == 4500000
    assert january['snapshot']['metrics']['spending_paise'] == 5500000
    assert report(client, headers, [acct['id']], '2026-02')['snapshot']['metrics']['spending_paise'] == 50000


def test_stale_review_and_changed_idempotency_payload_cannot_overwrite_api(client):
    headers = auth(client, 'ledger-stale@example.com')
    acct = account(client, headers)
    queued = upload(client, headers, acct['id'])
    current = process(client, headers, queued)
    stale = op(queued['revision'])
    assert client.post(f"/statement-imports/{current['id']}/resume", headers=headers, json=stale).status_code == 409
    completed, request = confirm(client, headers, current)
    rows = client.get(f"/statement-imports/{current['id']}/rows", headers=headers).json()
    changed = {**request, 'decisions': [{'row_id': rows[0]['id'], 'category': 'borrowing'}]}
    assert client.post(f"/statement-imports/{current['id']}/resume", headers=headers, json=changed).status_code == 409
    assert client.post(f"/statement-imports/{current['id']}/resume", headers=headers, json=op(current['revision'])).status_code == 409
    assert client.get(f"/statement-imports/{current['id']}", headers=headers).json() == completed
    assert report(client, headers, [acct['id']])['snapshot']['metrics']['income_paise'] == 4500000


def test_legacy_successful_confirmation_replay_keeps_original_outcome(client):
    headers = auth(client, 'ledger-legacy-replay@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id']))
    completed, request = confirm(client, headers, job)
    # Seed the immutable audit shape written before review receipts existed.
    legacy = {key: value for key, value in request.items() if key not in {'reviewed_row_ids', 'review_digest'}}
    legacy['idempotency_key'] = 'legacy-confirmation-0001'
    with client.session_factory() as db:
        original = db.query(LedgerCorrection).filter_by(operation_key=request['idempotency_key']).one()
        stored = {key: value for key, value in original.payload.items()
                  if key not in {'reviewed_row_ids', 'review_digest'}}
        stored['idempotency_key'] = legacy['idempotency_key']
        db.add(LedgerCorrection(id=str(uuid4()), user_id=original.user_id, account_id=acct['id'],
               target_id=job['id'], operation_key=legacy['idempotency_key'], before=original.before,
               after=completed, payload=stored))
        db.commit()
    response = client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=legacy)
    assert response.status_code == 200, response.text
    assert response.json() == completed
    assert len(report(client, headers, [acct['id']])['snapshot']['sources']) == 2


def test_split_correction_updates_totals_categories_and_export_preserves_history(client):
    headers = auth(client, 'ledger-splits@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id']))
    confirm(client, headers, job)
    original = report(client, headers, [acct['id']])
    before_csv, _ = csv_rows(client, headers, original['id'])
    expense = next(source for source in original['snapshot']['sources'] if source['amount_paise'] < 0)
    correction = op(expense['revision'], components=[
        {'category': 'loan_principal', 'amount_paise': -5000000},
        {'category': 'interest', 'amount_paise': -500000, 'budget_category': 'loan_interest'}])
    response = client.post(f"/ledger/{expense['entry_id']}/splits", headers=headers, json=correction)
    assert response.status_code == 200, response.text
    assert client.post(f"/ledger/{expense['entry_id']}/splits", headers=headers,
                       json={**correction, 'idempotency_key': 'stale-correction-0001'}).status_code == 409
    old = client.get(f"/monthly-reports/{original['id']}", headers=headers).json()
    assert old['stale'] is True and old['snapshot'] == original['snapshot']
    assert csv_rows(client, headers, original['id'])[0].content == before_csv.content
    fresh = report(client, headers, [acct['id']])
    assert fresh['snapshot']['metrics']['spending_paise'] == 500000
    assert fresh['snapshot']['metrics']['principal_paise'] == 5000000
    assert fresh['snapshot']['budget']['actual_paise'] == {'loan_interest': 500000}
    _, data = csv_rows(client, headers, fresh['id'])
    assert next(row for row in data if row['row_type'] == 'category')['value'] == '500000'
    assert next(row for row in data if row['metric'] == 'spending_paise')['value'] == '500000'


def test_month_and_account_filters_and_foreign_resources_are_scoped(client):
    owner, other = auth(client, 'ledger-owner@example.com'), auth(client, 'ledger-other@example.com')
    first, second = account(client, owner), account(client, owner, 'SYNTH_B')
    job = process(client, owner, upload(client, owner, first['id']))
    confirm(client, owner, job)
    one = report(client, owner, [first['id']])
    two = report(client, owner, [second['id']])
    both = report(client, owner, [first['id'], second['id']])
    report(client, owner, [first['id']], '2026-02')
    selected = client.get('/monthly-reports', headers=owner,
                          params={'month': '2026-01', 'account_ids': [first['id']]}).json()
    assert [view['id'] for view in selected] == [one['id']]
    assert client.get('/statement-imports', headers=owner, params={'account_id': second['id']}).json() == []
    assert client.get(f"/monthly-reports/{both['id']}/transactions", headers=owner,
                      params={'account_id': second['id']}).json()['sources'] == []
    assert client.get(f"/monthly-reports/{both['id']}/transactions", headers=owner,
                      params={'offset': 1}).json()['sources'] == both['snapshot']['sources'][1:]
    assert client.get('/statement-imports', headers=other).json() == []
    assert client.get('/monthly-reports', headers=other).json() == []
    resources = [f"/statement-imports/{job['id']}", f"/statement-imports/{job['id']}/rows",
                 f"/statement-imports/{job['id']}/comparison", f"/statement-imports/{job['id']}/events",
                 f"/statement-documents/{job['document_id']}/content",
                 f"/monthly-reports/{one['id']}", f"/monthly-reports/{one['id']}/transactions",
                 f"/monthly-reports/{one['id']}/export.csv", f"/monthly-reports/{one['id']}/export.pdf",
                 f"/monthly-reports/{one['id']}/export?format=pdf"]
    for path in resources:
        foreign = client.get(path, headers=other)
        missing_path = path.replace(job['id'], 'missing').replace(job['document_id'], 'missing').replace(one['id'], 'missing')
        missing = client.get(missing_path, headers=other)
        assert foreign.status_code == missing.status_code == 404, (path, foreign.text)
        assert foreign.json()['message'] == missing.json()['message']
    for action in ('resume', 'cancel', 'reverse', 'reprocess'):
        assert client.post(f"/statement-imports/{job['id']}/{action}", headers=other, json=op(job['revision'])).status_code == 404
    assert client.post(f"/statement-accounts/{first['id']}/uploads", headers={**other, 'Content-Type': 'text/csv'}, content=load()).status_code == 404
    assert client.get('/monthly-reports', headers=other, params={'account_ids': [first['id']]}).status_code == 404
    assert client.get('/statement-imports', headers=other, params={'account_id': first['id']}).status_code == 404
    assert client.post('/monthly-reports', headers=other, json={
        'month': '2026-01', 'account_ids': [first['id']], 'expected_vector': {}}).status_code == 404


@pytest.mark.parametrize('content,code', [
    (b'not a supported statement', 'unsupported_format'),
    (load().replace(b'date,description,reference,signed_rupees,category', b'wrong,columns'), 'unsupported_columns'),
    (load().replace(b'45000', b'NaN'), 'invalid_statement'),
    (load().replace(b'2026-01-01', b'2026-99-01'), 'invalid_statement'),
], ids=['unsupported-layout', 'unsupported-columns', 'invalid-money', 'invalid-date'])
def test_parse_failures_have_actionable_errors_and_never_publish(client, content, code):
    headers = auth(client, 'ledger-parse@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id'], content))
    assert job['state'] == 'quarantined' and job['error_code'] == code
    assert job['error_message'] and len(job['error_message']) > 20
    assert job['allowed_actions'] == ['cancel', 'reprocess']
    assert client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=op(job['revision'])).status_code == 409
    assert report(client, headers, [acct['id']])['snapshot']['sources'] == []


def test_unverified_mapped_csv_keeps_unknown_balances_and_requires_acknowledgement(client):
    headers = auth(client, 'ledger-mapped@example.com')
    acct = account(client, headers)
    path = f"/statement-accounts/{acct['id']}"
    payload = {'csv_text': 'date,description,amount\n2026-01-02,Invented credit,1200.01\n2026-01-03,Invented debit,-200.02\n',
               'mapping': {'date_column': 0, 'date_format': '%Y-%m-%d', 'description_column': 1,
                           'amount_mode': 'signed', 'amount_column': 2}}
    preview = client.post(path + '/mapped-preview', headers=headers, json=payload)
    assert preview.status_code == 200 and preview.json()['row_count'] == 2
    response = client.post(path + '/mapped-uploads', headers=headers,
                           json={**payload, 'confirm': True, 'expected_rows': 2})
    assert response.status_code == 202
    job = process(client, headers, response.json())
    assert job['opening_paise'] is job['closing_paise'] is job['difference_paise'] is None
    assert client.post(f"/statement-imports/{job['id']}/resume", headers=headers, json=op(job['revision'])).status_code == 409
    confirm(client, headers, job, acknowledge_unverified=True)
    view = report(client, headers, [acct['id']])
    assert view['snapshot']['metrics']['eligible_contribution_paise'] is None
    assert view['snapshot']['metrics']['classification_complete'] is False
    assert view['snapshot']['metrics']['unclassified_credit_paise'] == 120001
    assert view['snapshot']['metrics']['unclassified_debit_paise'] == 20002
    assert view['snapshot']['selected_scope_complete'] is False
    _, data = csv_rows(client, headers, view['id'])
    unknown = next(row for row in data if row['metric'] == 'eligible_contribution_paise')
    assert unknown['value'] == '' and json.loads(unknown['details_json'])['status'] == 'unknown'


def test_pdf_export_supported_import_unsupported_and_gate_stays_off(client, monkeypatch):
    headers = auth(client, 'ledger-formats@example.com')
    acct = account(client, headers)
    view = report(client, headers, [acct['id']])
    formats = client.get('/statement-formats', headers=headers).json()
    assert formats['synthetic_only'] is True and formats['report_exports']['supported'] == ['csv', 'pdf']
    assert formats['report_exports']['pdf'] == 'current_finalized_snapshot_only'
    for suffix in ('/export.pdf', '/export?format=pdf'):
        response = client.get(f"/monthly-reports/{view['id']}{suffix}", headers=headers)
        # Owner-approved renderer replaces the previous honest 415 export stub.
        assert response.status_code == 200 and response.content.startswith(b'%PDF-')
    response = client.post(f"/statement-accounts/{acct['id']}/uploads",
                           headers={**headers, 'Content-Type': 'application/pdf'}, content=b'%PDF-fictional')
    assert response.status_code == 415
    monkeypatch.setattr(config, 'SYNTHETIC_STATEMENTS_ENABLED', False)
    assert client.get('/statement-formats', headers=headers).json()['enabled'] is False
    assert client.post(f"/statement-accounts/{acct['id']}/uploads",
                       headers={**headers, 'Content-Type': 'text/csv'}, content=load()).status_code == 503


@pytest.mark.parametrize('content,code', [
    (load('mismatch.csv'), 'balance_mismatch'),
    (load().replace(b'SYNTH_A', b'SYNTH_B'), 'account_mismatch'),
], ids=['balance', 'account'])
def test_mismatched_source_explicitly_blocks_confirmation_api(client, content, code):
    headers = auth(client, 'ledger-mismatch@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id'], content))
    assert job['state'] == 'needs_review' and job['error_code'] == code
    assert job['allowed_actions'] == ['cancel']
    assert 'confirmation is blocked' in job['error_message'].lower()
    assert 'corrected' in job['error_message'].lower()
    assert client.post(f"/statement-imports/{job['id']}/resume", headers=headers,
                       json=op(job['revision'], acknowledge_unverified=True)).status_code == 409
    assert report(client, headers, [acct['id']])['snapshot']['sources'] == []


def test_report_validation_and_csv_receipt_match_selected_snapshot_api(client):
    headers = auth(client, 'ledger-receipt@example.com')
    acct = account(client, headers)
    old_vector = client.get('/statement-accounts/vector', headers=headers).json()
    job = process(client, headers, upload(client, headers, acct['id'],
                                       load().replace(b'Synthetic expenses', b'=1+1')))
    confirm(client, headers, job)
    stale = client.post('/monthly-reports', headers=headers, json={
        'month': '2026-01', 'account_ids': [acct['id']], 'expected_vector': old_vector})
    assert stale.status_code == 409
    vector = client.get('/statement-accounts/vector', headers=headers).json()
    for month, identities in [('2026-13', [acct['id']]), ('0000-01', [acct['id']]),
                              ('2026-01', []), ('2026-01', [acct['id'], acct['id']])]:
        assert client.post('/monthly-reports', headers=headers, json={
            'month': month, 'account_ids': identities, 'expected_vector': vector}).status_code == 422
    assert client.get('/monthly-reports', headers=headers,
                      params={'account_ids': [acct['id'], acct['id']]}).status_code == 422
    view = report(client, headers, [acct['id']])
    _, data = csv_rows(client, headers, view['id'])
    receipt = json.loads(next(row['details_json'] for row in data if row['row_type'] == 'report'))
    assert receipt['csv_schema'] == 'monthly-report.v2'
    assert receipt['month'] == view['month'] and receipt['vector'] == view['vector']
    assert receipt['account_ids'] == view['snapshot']['account_ids']
    assert receipt['selected_scope_complete'] == view['snapshot']['selected_scope_complete']
    assert receipt['household_coverage'] == view['snapshot']['household_coverage']
    coverage = {row['account_id']: json.loads(row['details_json']) for row in data if row['row_type'] == 'coverage'}
    assert coverage == view['snapshot']['coverage']
    actuals = {row['metric']: int(row['value']) for row in data if row['row_type'] == 'category'}
    assert actuals == view['snapshot']['budget']['actual_paise']
    values = {row['metric']: row['value'] for row in data if row['row_type'] == 'metric'}
    assert set(values) == set(view['snapshot']['metrics'])
    assert values['classification_complete'] == 'true'
    source = next(row for row in data if row['row_type'] == 'source' and row['amount_paise'] == '-5500000')
    assert source['description'] == "'=1+1" and source['account_id'] == acct['id']
    details = json.loads(source['details_json'])
    original = next(s for s in view['snapshot']['sources'] if s['entry_id'] == source['entry_id'])
    assert details == {key: original[key] for key in ('components', 'evidence', 'revision', 'origin')}
    outside = account(client, headers, 'SYNTH_C')
    assert client.get(f"/monthly-reports/{view['id']}/transactions", headers=headers,
                      params={'account_id': outside['id']}).status_code == 422
