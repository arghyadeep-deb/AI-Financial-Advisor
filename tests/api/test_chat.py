"""T106 — chat idempotency, outage fallback, stream contract, contradiction guard (providers mocked)."""
import json
import uuid

import pytest

import backend.services.chat_service as cs
from backend.models.models import Message
from utils.llm_brain import ProviderUnavailable, StreamInterrupted

PW = "Correct-Horse-9"
DEFICIT = {"age": 30, "employment_type": "salaried", "monthly_income": 45000, "monthly_expenses": 55000,
           "risk_tolerance": "moderate", "investment_horizon": "long"}


@pytest.fixture
def me(client):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"c-{uuid.uuid4().hex[:8]}@example.com",
                                             "full_name": "Chat User", "password": PW}).json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.post("/profile", json=DEFICIT, headers=h).status_code == 200
    # These tests exercise the model path, so the account grants the model_inference choice first.
    granted = client.post("/privacy/consents", headers=h, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"})
    assert granted.status_code == 201
    return h


def grant_model(client, headers):
    """Record the model_inference choice so the test reaches the model path."""
    response = client.post("/privacy/consents", headers=headers, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"})
    assert response.status_code == 201


def count(client, role=None):
    db = client.session_factory()
    try:
        q = db.query(Message)
        return (q.filter_by(role=role) if role else q).count()
    finally:
        db.close()


def sse(resp):
    return [json.loads(l[6:]) for l in resp.text.splitlines() if l.startswith("data: ")]


def test_retry_with_same_client_message_id_is_idempotent(client, me, monkeypatch):
    calls = []
    monkeypatch.setattr(cs, "call_llm", lambda **kw: calls.append(1) or "Your expenses exceed income; trim spending first.")
    cid = uuid.uuid4().hex
    first = client.post("/chat", json={"message": "How am I doing?", "client_message_id": cid}, headers=me).json()
    again = client.post("/chat", json={"message": "How am I doing?", "thread_id": first["thread_id"],
                                       "client_message_id": cid}, headers=me).json()
    assert first["replayed"] is False and again["replayed"] is True and again["reply"] == first["reply"]
    assert len(calls) == 1                                   # the model is not called twice
    assert count(client, "user") == 1 and count(client, "assistant") == 1


def test_same_id_with_different_text_is_a_conflict(client, me, monkeypatch):
    monkeypatch.setattr(cs, "call_llm", lambda **kw: "ok")
    cid = uuid.uuid4().hex
    t = client.post("/chat", json={"message": "first", "client_message_id": cid}, headers=me).json()["thread_id"]
    r = client.post("/chat", json={"message": "different", "thread_id": t, "client_message_id": cid}, headers=me)
    assert r.status_code == 409 and r.json()["code"] == "idempotency_conflict"
    assert count(client, "user") == 1


def test_outage_returns_deterministic_reply_from_verified_numbers_and_is_flagged(client, me, monkeypatch):
    def boom(**kw):
        raise ProviderUnavailable("down")
    monkeypatch.setattr(cs, "call_llm", boom)
    out = client.post("/chat", json={"message": "Can I start a SIP?", "client_message_id": uuid.uuid4().hex},
                      headers=me).json()
    assert out["status"] == "degraded"
    text = out["reply"]
    assert "Rs 10,000" in text and "exceed your income" in text and "nothing to invest" in text
    assert "27,500" not in text


def test_reply_claiming_surplus_during_deficit_is_replaced(client, me, monkeypatch):
    monkeypatch.setattr(cs, "call_llm", lambda **kw: "You have a monthly surplus of Rs 10,000, start a SIP now!")
    out = client.post("/chat", json={"message": "invest?", "client_message_id": uuid.uuid4().hex}, headers=me).json()
    assert out["status"] == "degraded" and "monthly surplus" not in out["reply"].lower()


def test_stream_contract_and_idempotent_replay(client, me, monkeypatch):
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter(["Spend ", "less ", "first."]))
    cid = uuid.uuid4().hex
    r = client.post("/chat/stream", json={"message": "help", "client_message_id": cid}, headers=me)
    ev = sse(r)
    assert [e["chunk"] for e in ev if "chunk" in e] == ["Spend ", "less ", "first."]
    done = ev[-1]
    assert done["done"] is True and done["full_reply"] == "Spend less first." and done["replayed"] is False
    again = sse(client.post("/chat/stream", json={"message": "help", "thread_id": done["thread_id"],
                                                  "client_message_id": cid}, headers=me))
    assert again[-1]["replayed"] is True and again[-1]["full_reply"] == "Spend less first."
    assert count(client, "assistant") == 1


def test_stream_outage_gives_degraded_fallback(client, me, monkeypatch):
    def dead(**kw):
        raise ProviderUnavailable("down")
        yield  # pragma: no cover
    monkeypatch.setattr(cs, "stream_llm", dead)
    ev = sse(client.post("/chat/stream", json={"message": "help", "client_message_id": uuid.uuid4().hex}, headers=me))
    assert ev[-1]["done"] and ev[-1]["status"] == "degraded" and "10,000" in ev[-1]["full_reply"]


def test_interrupted_stream_stores_no_assistant_message_and_retry_completes(client, me, monkeypatch):
    def broken(**kw):
        yield "partial "
        raise StreamInterrupted("cut")
    monkeypatch.setattr(cs, "stream_llm", broken)
    cid = uuid.uuid4().hex
    ev = sse(client.post("/chat/stream", json={"message": "help", "client_message_id": cid}, headers=me))
    assert ev[-1]["retryable"] is True and "error" in ev[-1]
    assert count(client, "assistant") == 0 and count(client, "user") == 1
    thread = ev[-1]["thread_id"]
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter(["Complete answer."]))
    ev2 = sse(client.post("/chat/stream", json={"message": "help", "thread_id": thread, "client_message_id": cid},
                          headers=me))
    assert ev2[-1]["done"] and ev2[-1]["full_reply"] == "Complete answer."
    assert count(client, "user") == 1 and count(client, "assistant") == 1


def test_chat_without_profile_asks_for_one_instead_of_inventing_numbers(client, monkeypatch):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"n-{uuid.uuid4().hex[:8]}@example.com",
                                             "full_name": "No Profile", "password": PW}).json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    grant_model(client, h)
    seen = {}
    monkeypatch.setattr(cs, "call_llm", lambda **kw: seen.update(kw) or "Please complete your profile.")
    out = client.post("/chat", json={"message": "hi", "client_message_id": uuid.uuid4().hex}, headers=h)
    assert out.status_code == 200 and "missing or incomplete" in seen["system_prompt"]


@pytest.mark.parametrize('stream', [False, True])
@pytest.mark.parametrize('fallback', [False, True])
def test_figures_used_are_exact_stored_and_replayed(client, me, monkeypatch, stream, fallback):
    def answer(**kw):
        if fallback:
            raise ProviderUnavailable('synthetic outage')
        return 'Your monthly shortfall is Rs 10,000.'
    def chunks(**kw):
        yield answer(**kw)
    monkeypatch.setattr(cs, 'call_llm', answer)
    monkeypatch.setattr(cs, 'stream_llm', chunks)
    path = '/chat/stream' if stream else '/chat'
    body = {'message': 'Explain my figures', 'client_message_id': uuid.uuid4().hex}
    response = client.post(path, json=body, headers=me)
    out = sse(response)[-1] if stream else response.json()
    figures = out['figures_used']
    shortfall = next(f for f in figures if f['label'] == 'Monthly shortfall')
    assert shortfall['value'] == '10000.00'
    assert shortfall['status'] == 'unverified'  # Declared profile is not bank evidence.
    assert shortfall['source'] == 'declared_profile'
    assert all(isinstance(f['value'], str) for f in figures)
    history = client.get(f"/chat/history/{out['thread_id']}", headers=me).json()
    assert history['messages'][-1]['figures_used'] == figures
    assert client.post('/profile', json={**DEFICIT, 'monthly_income': 65000}, headers=me).status_code == 200
    replay_response = client.post(path, json=body, headers=me)
    replay = sse(replay_response)[-1] if stream else replay_response.json()
    assert replay['replayed'] and replay['figures_used'] == figures


def test_figures_used_without_snapshot_are_empty(client, monkeypatch):
    from tests.test_stage_c_platform import auth
    headers = auth(client)
    grant_model(client, headers)
    monkeypatch.setattr(cs, 'call_llm', lambda **kw: 'Please complete your profile.')
    out = client.post('/chat', json={'message': 'hello'}, headers=headers).json()
    assert out['figures_used'] == []


@pytest.mark.parametrize('stream', [False, True])
@pytest.mark.parametrize('fallback', [False, True])
def test_reply_source_survives_reopen_and_replay(client, me, monkeypatch, stream, fallback):
    def answer(**kw):
        if fallback:
            raise ProviderUnavailable('synthetic outage')
        return 'Reduce spending first.'
    def chunks(**kw):
        yield answer(**kw)
    monkeypatch.setattr(cs, 'call_llm', answer)
    monkeypatch.setattr(cs, 'stream_llm', chunks)
    body = {'message': 'help', 'client_message_id': uuid.uuid4().hex}
    path = '/chat/stream' if stream else '/chat'
    response = client.post(path, json=body, headers=me)
    out = sse(response)[-1] if stream else response.json()
    source = 'rules_only' if fallback else 'ai'
    assert out['reply_source'] == source
    for endpoint in [f"/chat/history/{out['thread_id']}", f"/threads/{out['thread_id']}/history",
                     f"/threads/{out['thread_id']}"]:
        rows = client.get(endpoint, headers=me).json()['messages']
        assert rows[-1]['reply_source'] == source
        assert rows[0]['reply_source'] == 'unknown'
        assert rows[-1]['figures_used'] == out['figures_used']
    response = client.post(path, json=body, headers=me)
    replay = sse(response)[-1] if stream else response.json()
    assert replay['replayed'] and replay['reply_source'] == source


def test_old_message_source_is_unknown_even_with_degraded_status(client, me, monkeypatch):
    monkeypatch.setattr(cs, 'call_llm', lambda **kw: 'Reduce spending first.')
    out = client.post('/chat', json={'message': 'help', 'client_message_id': 'old-turn'}, headers=me).json()
    with client.session_factory() as db:
        row = db.query(Message).filter_by(role='assistant').one()
        row.extra_data = {'status': 'degraded'}
        db.commit()
    for endpoint in [f"/chat/history/{out['thread_id']}", f"/threads/{out['thread_id']}/history",
                     f"/threads/{out['thread_id']}"]:
        row = client.get(endpoint, headers=me).json()['messages'][-1]
        assert row['reply_source'] == 'unknown' and row['figures_used'] == []
    replay = client.post('/chat', json={'message': 'help', 'client_message_id': 'old-turn'}, headers=me).json()
    assert replay['reply_source'] == 'unknown'


def test_stream_rejected_answer_persists_rules_only_receipt(client, me, monkeypatch):
    monkeypatch.setattr(cs, 'stream_llm', lambda **kw: iter(['You have a monthly surplus of Rs 10,000.']))
    out = sse(client.post('/chat/stream', json={'message': 'help', 'client_message_id': 'rejected-stream'},
                          headers=me))[-1]
    assert out['replace'] and out['reply_source'] == 'rules_checks'
    assert next(f for f in out['figures_used'] if f['label'] == 'Monthly shortfall')['value'] == '10000.00'
    saved = client.get(f"/threads/{out['thread_id']}", headers=me).json()['messages'][-1]
    assert saved['reply_source'] == 'rules_checks' and saved['figures_used'] == out['figures_used']


@pytest.mark.parametrize('stream', [False, True])
def test_ledger_rules_reply_includes_receipt_without_model_call(client, me, monkeypatch, stream):
    from dataclasses import replace
    from engines.cashflow import build_snapshot
    snap = replace(build_snapshot({'income_paise': 4500000, 'expenses_paise': 5500000}, owner_id=1),
                   coverage='observed_ledger;partial_or_unverified', as_of='2026-01')
    monkeypatch.setattr(cs.ChatService, '_snapshot', lambda *args: snap)
    def no_model(**kw):
        pytest.fail('Ledger rules reply must not call a model')
    monkeypatch.setattr(cs, 'call_llm', no_model)
    monkeypatch.setattr(cs, 'stream_llm', no_model)
    response = client.post('/chat/stream' if stream else '/chat', json={'message': 'help'}, headers=me)
    out = sse(response)[-1] if stream else response.json()
    assert out['reply_source'] == 'rules_only'
    assert next(f for f in out['figures_used'] if f['label'] == 'Monthly shortfall')['value'] == '10000.00'
    assert client.get(f"/threads/{out['thread_id']}", headers=me).json()['messages'][-1]['figures_used'] == out['figures_used']
