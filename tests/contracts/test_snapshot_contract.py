"""T114 - versioned finance-snapshot contract: same snapshot on API, chat and export; conflicts and staleness explicit.

Synthetic data only: profile 100,000 income / 10,000 expenses declared, ledger month 2026-01 observed.
"""
import csv
import io
import json
import uuid

import pytest

import backend.services.chat_service as chat
from tests.finance.test_analysis_api import BASE
from tests.test_stage_c_platform import auth
from tests.test_stage_c_statements import imported, publish, synthetic_config  # noqa: F401 (autouse fixture)
from tests.test_stage_d import report


def _ledger_user(client, profile=True):
    h = auth(client, f'c-{uuid.uuid4().hex[:6]}@example.com')
    if profile:
        assert client.post('/profile', headers=h, json={**BASE, 'monthly_income': 100000,
                                                        'monthly_expenses': 10000}).status_code == 200
    with client.session_factory() as db:
        from backend.models.models import User
        from backend.schemas.statements import AccountCreate
        from backend.services.statement_service import create_account
        owner = db.query(User).order_by(User.id.desc()).first()
        account = create_account(db, owner.id, AccountCreate(label='Synthetic', token='SYNTH_A'))
        publish(db, owner, imported(db, owner, account))
        created = report(db, owner, account)
        return h, owner.id, (created['id'] if isinstance(created, dict) else created.id)


def test_snapshot_contract_envelope_and_conflicts_are_explicit(client):
    h, _, report_id = _ledger_user(client)
    body = client.get('/finance-snapshot', headers=h).json()
    snap = body['snapshot']
    assert body['contract_version'] == 'finance-snapshot.v1' and body['snapshot_id'] == snap['snapshot_id']
    assert snap['schema_version'] == 1 and snap['rule_versions']['cashflow'] and snap['rule_versions']['precedence']
    assert snap['rule_versions']['ledger_report']
    vec = snap['source_revision_vector']
    assert vec['ledger_report_id'] == report_id and vec['profile_revision'] and vec['accounts']
    conflicts = {c['metric']: c for c in snap['source_conflicts']}
    income = conflicts['income_paise']
    assert income['profile_paise'] == 10_000_000 and income['used_source'] == 'ledger'
    assert income['ledger_paise'] == snap['income_paise'] != income['profile_paise'] + income['ledger_paise']
    assert income['conflict'] is True and income['combined'] is False
    assert income['ledger_source_id'] == report_id and income['period'] == '2026-01'
    assert snap['income_paise'] == income['ledger_paise']
    assert client.get('/finance-snapshot', headers=h).json()['snapshot_id'] == body['snapshot_id']


def test_missing_profile_is_unknown_not_zero(client):
    h, _, _ = _ledger_user(client, profile=False)
    snap = client.get('/finance-snapshot', headers=h).json()['snapshot']
    for key in ('savings_paise', 'investments_paise', 'debt_balance_paise', 'emergency_gap_paise',
                'reserve_funding_paise', 'credit_score'):
        assert snap[key] is None, key
    assert 'profile' in snap['missing_inputs']
    assert all(c['profile_paise'] is None and c['status'] == 'profile_unknown' and c['conflict'] is False
               for c in snap['source_conflicts'])


def test_same_snapshot_in_api_analysis_chat_and_export(client, monkeypatch):
    h, owner_id, report_id = _ledger_user(client)
    api = client.get('/finance-snapshot', headers=h).json()
    state = client.get('/analysis/state', headers=h).json()['snapshot']
    assert {k: v for k, v in state.items() if k != 'created_at'} == {
        k: v for k, v in api['snapshot'].items() if k != 'created_at'}   # created_at is generation wall-clock
    from agents.graph_executor import GraphExecutor
    monkeypatch.setattr(GraphExecutor, 'execute_single', lambda *a: {'results': {}, 'errors': {}})
    analysis = client.post('/analysis', headers=h, json={'analysis_type': 'investment',
                                                         'expected_snapshot_id': api['snapshot_id']})
    assert analysis.status_code == 200, analysis.text
    used = analysis.json()['snapshot']
    for key in ('snapshot_id', 'source_revision_vector', 'rule_versions', 'income_paise', 'expenses_paise',
                'surplus_paise', 'shortfall_paise', 'source_conflicts'):
        assert used[key] == api['snapshot'][key], key
    with client.session_factory() as db:
        from backend.services.chat_service import ChatService
        chat_snap = ChatService(db)._snapshot(owner_id)
        assert chat_snap.snapshot_id == api['snapshot_id']
        assert chat_snap.source_revision_vector == api['snapshot']['source_revision_vector']
        prompts = ChatService(db)._build_prompts(owner_id, 'Synthetic', 'hello', 1, chat_snap)
    from backend.core.money import format_inr
    text = ' '.join(str(p) for p in prompts)
    assert format_inr(api['snapshot']['shortfall_paise']) in text and api['snapshot']['as_of'] in text
    csv_text = client.get(f'/monthly-reports/{report_id}/export?format=csv', headers=h).text
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    head = next(r for r in rows if r['row_type'] == 'report')
    details = json.loads(head['details_json'])
    assert head['report_id'] == api['snapshot']['source_revision_vector']['ledger_report_id']
    assert details['vector'] == api['snapshot']['source_revision_vector']['accounts']
    assert head['rule_version'] == api['snapshot']['rule_versions']['ledger_report']
    metric = {r['metric']: int(r['value']) for r in rows if r['row_type'] == 'metric' and r['value'].lstrip('-').isdigit()}
    s = api['snapshot']
    assert (metric['income_paise'], metric['spending_paise'], metric['recognized_surplus_paise'],
            metric['shortfall_paise']) == (s['income_paise'], s['expenses_paise'], s['surplus_paise'],
                                           s['shortfall_paise'])


def test_stale_snapshot_is_refused_by_analysis_and_chat(client, monkeypatch):
    h, owner_id, _ = _ledger_user(client)
    old = client.get('/finance-snapshot', headers=h).json()['snapshot_id']
    assert client.post('/profile', headers=h, json={**BASE, 'monthly_income': 120000,
                                                    'monthly_expenses': 10000}).status_code == 200
    fresh = client.get('/finance-snapshot', headers=h).json()['snapshot_id']
    assert fresh != old

    def forbidden(**kwargs):
        pytest.fail('no provider call may happen for a stale request')
    monkeypatch.setattr(chat, 'call_llm', forbidden)
    monkeypatch.setattr(chat, 'stream_llm', forbidden)
    for path, body in (('/analysis', {'analysis_type': 'health'}),
                       ('/chat', {'message': 'hi there', 'client_message_id': 'stale-chat-0001'}),
                       ('/chat/stream', {'message': 'hi there', 'client_message_id': 'stale-chat-0002'})):
        r = client.post(path, headers=h, json={**body, 'expected_snapshot_id': old})
        assert r.status_code == 409, (path, r.text)
        detail = r.json().get('detail')
        assert detail['code'] == 'stale_snapshot' and detail['current_snapshot_id'] == fresh
    with client.session_factory() as db:
        from backend.models.models import Analysis, Message
        assert db.query(Analysis).filter_by(user_id=owner_id).count() == 0
        assert db.query(Message).filter_by(user_id=owner_id).count() == 0
