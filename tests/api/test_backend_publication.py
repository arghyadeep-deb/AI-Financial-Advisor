"""Synthetic regressions for A / FR-01..03,05..07,13..14; no providers."""
import json
import uuid
from datetime import datetime, timedelta

import pytest

from backend.models.models import Analysis, FinancialProfile, Message, Thread
from backend.services import chat_service as cs
from backend.services.finance_snapshot_service import current_snapshot
from engines.advice import contribution_eligibility, incompatible_instruction
from engines.cashflow import build_snapshot
from utils.llm_brain import StreamInterrupted


PROFILE = dict(age=30, employment_type="salaried", monthly_income="65000",
               monthly_expenses="55000", existing_savings="30000",
               existing_investments="0", existing_debts="0", monthly_debt_payment="0",
               risk_tolerance="moderate", investment_horizon="long")
UNSAFE = "Start SIP immediately"


def account(client, mode="zero"):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"publication-{uuid.uuid4().hex}@example.com",
        "full_name": "Synthetic Owner", "password": "Correct-Horse-9"}).json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    # Model paths need the model_inference choice; these tests check what the model output may publish.
    assert client.post("/privacy/consents", headers=headers, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"}).status_code == 201
    if mode != "absent":
        values = dict(PROFILE)
        if mode == "unknown":
            for key in ("existing_savings", "existing_investments", "existing_debts"):
                values.pop(key)
        if mode == "positive":
            values.update(monthly_income="200000", existing_savings="330000")
        assert client.post("/profile", headers=headers, json=values).status_code == 200
    return headers, body["user_id"]


def events(response):
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


def test_profile_status_absent_present_revision_and_owner_isolation(client):
    first, _ = account(client, "absent")
    other, _ = account(client)
    assert client.get("/profile/status", headers=first).json() == {"exists": False, "revision": None}
    assert client.get("/profile", headers=first).status_code == 404
    assert client.get("/profile/status", headers=other).json() == {"exists": True, "revision": 1}
    assert client.post("/profile", headers=other, json={**PROFILE, "monthly_income": "66000", "expected_revision": 1}).status_code == 200
    assert client.get("/profile/status", headers=other).json() == {"exists": True, "revision": 2}
    assert client.get("/profile/status").status_code == 401


@pytest.mark.parametrize("mode", ["zero", "unknown", "absent"])
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("instruction", [UNSAFE, "Continue your monthly SIP.",
                                        "Resume your monthly investments.", "Invest-now in equity."])
def test_new_chat_withholds_ineligible_instruction_before_any_event(client, monkeypatch, mode, stream, instruction):
    headers, owner = account(client, mode)
    monkeypatch.setattr(cs.ChatService, "_build_prompts", lambda *args: ("test", "test"))
    monkeypatch.setattr(cs, "call_llm", lambda **kw: instruction)
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter([instruction[:8], instruction[8:]]))
    payload = {"message": "What next?", "client_message_id": uuid.uuid4().hex}
    if stream:
        emitted = events(client.post("/chat/stream", headers=headers, json=payload))
        assert instruction not in "".join(e.get("chunk", "") for e in emitted)
        reply = emitted[-1]["full_reply"]
        assert emitted[-1]["status"] == "degraded"
    else:
        body = client.post("/chat", headers=headers, json=payload).json()
        reply = body["reply"]
        assert body["status"] == "degraded"
    assert instruction not in reply
    with client.session_factory() as db:
        assert not incompatible_instruction(reply, contribution_eligibility(snapshot=current_snapshot(db, owner)))
        saved = db.query(Message).filter_by(user_id=None, role="assistant").one()
        assert instruction not in saved.content


def test_incomplete_profile_retains_known_flow_and_unknown_balances(client):
    headers, owner = account(client, "unknown")
    with client.session_factory() as db:
        snap = current_snapshot(db, owner)
        assert snap is not None
        assert snap.surplus_paise == 1000000
        assert snap.savings_paise is None and snap.investments_paise is None and snap.debt_balance_paise is None
        assert snap.emergency_gap_paise is None and snap.reserve_funding_paise is None
        assert snap.available_contribution_paise is None
        row = db.query(FinancialProfile).filter_by(user_id=owner).one()
        assert row.existing_savings_paise is None
    body = client.get("/analysis/state", headers=headers).json()
    assert body["snapshot"]["available_contribution_paise"] is None


def test_interrupted_stream_emits_no_unvalidated_partial_text(client, monkeypatch):
    headers, _ = account(client)
    monkeypatch.setattr(cs.ChatService, "_build_prompts", lambda *args: ("test", "test"))
    def broken(**kw):
        yield UNSAFE
        raise StreamInterrupted("synthetic interruption")
    monkeypatch.setattr(cs, "stream_llm", broken)
    emitted = events(client.post("/chat/stream", headers=headers,
        json={"message": "What next?", "client_message_id": uuid.uuid4().hex}))
    assert not any("chunk" in e for e in emitted)
    assert emitted[-1]["retryable"] is True
    with client.session_factory() as db:
        assert db.query(Message).filter_by(role="assistant").count() == 0


def test_stream_checks_late_overcapacity_amount_before_emitting_positive_profile_chunks(client, monkeypatch):
    headers, _ = account(client, "positive")
    monkeypatch.setattr(cs.ChatService, "_build_prompts", lambda *args: ("test", "test"))
    unsafe = "Start SIP of Rs 99,99,99,999"
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter(["Start SIP ", "of Rs 99,99,99,999"]))
    emitted = events(client.post("/chat/stream", headers=headers,
        json={"message": "What next?", "client_message_id": uuid.uuid4().hex}))
    assert unsafe not in "".join(e.get("chunk", "") for e in emitted)
    assert unsafe not in emitted[-1]["full_reply"]
    assert emitted[-1]["status"] == "degraded"


def legacy_turn(client, owner, instruction=UNSAFE):
    cid = uuid.uuid4().hex
    receipt = [{"label": "Legacy fact", "value": "1234.56", "unit": "INR", "source": "declared_profile"}]
    with client.session_factory() as db:
        thread = Thread(user_id=owner, title="Synthetic old turn", thread_type="chat")
        db.add(thread)
        db.flush()
        db.add(Message(thread_id=thread.id, user_id=owner, role="user", content="What next?", client_message_id=cid))
        msg = Message(thread_id=thread.id, role="assistant", content=instruction, client_message_id=cid,
                      extra_data={"status": "ok", "reply_source": "ai", "figures_used": receipt})
        db.add(msg)
        db.commit()
        return thread.id, cid, msg.id, receipt


@pytest.mark.parametrize("instruction", [UNSAFE, "Continue your monthly SIP."])
def test_chat_context_withholds_legacy_assistant_instruction_without_rewriting_it(client, monkeypatch, instruction):
    headers, owner = account(client)
    thread, _, message_id, _ = legacy_turn(client, owner, instruction)
    seen = {}
    monkeypatch.setattr(cs, "call_llm", lambda **kw: seen.update(kw) or "Review spending first.")
    response = client.post("/chat", headers=headers, json={"thread_id": thread,
        "message": "Explain the next step", "client_message_id": uuid.uuid4().hex})
    assert response.status_code == 200, response.text
    assert instruction not in seen["user_message"]
    assert "Earlier advice is withheld" in seen["user_message"]
    with client.session_factory() as db:
        assert db.get(Message, message_id).content == instruction


@pytest.mark.parametrize("mode", ["zero", "unknown", "absent"])
@pytest.mark.parametrize("instruction", [UNSAFE, "Continue your monthly SIP.", "Resume investing now."])
def test_legacy_chat_all_reads_and_replays_guard_without_mutating_receipt(client, monkeypatch, mode, instruction):
    headers, owner = account(client, mode)
    thread, cid, message_id, receipt = legacy_turn(client, owner, instruction)
    monkeypatch.setattr(cs, "call_llm", lambda **kw: pytest.fail("Replay must not call a provider"))
    for url in (f"/threads/{thread}/history", f"/threads/{thread}", f"/chat/history/{thread}"):
        response = client.get(url, headers=headers)
        assert response.status_code == 200, response.text
        messages = response.json()["messages"]
        assert messages[0]["content"] == "What next?"
        saved = next(m for m in messages if m["role"] == "assistant")
        assert instruction not in saved["content"], url
        assert saved["figures_used"] == receipt and saved["reply_source"] == "ai"
        assert saved["publication"]["status"] == "withheld"
    for stream in (False, True):
        response = client.post("/chat/stream" if stream else "/chat", headers=headers,
            json={"thread_id": thread, "message": "What next?", "client_message_id": cid})
        body = events(response)[-1] if stream else response.json()
        assert body["replayed"] is True
        assert instruction not in body["full_reply" if stream else "reply"]
        assert body["figures_used"] == receipt and body["reply_source"] == "ai"
        assert body["publication"]["status"] == "withheld"
    with client.session_factory() as db:
        saved = db.get(Message, message_id)
        assert saved.content == instruction and saved.figures_used == receipt
        assert db.query(Message).filter_by(thread_id=thread).count() == 2


@pytest.mark.parametrize("capacity", [0, None, "missing"])
@pytest.mark.parametrize("current_mode", ["zero", "positive", "unknown", "absent"])
@pytest.mark.parametrize("instruction", [UNSAFE, "Continue your monthly SIP."])
def test_legacy_analysis_guards_every_narrative_using_its_own_snapshot(client, capacity, current_mode, instruction):
    headers, owner = account(client, current_mode)
    historical = build_snapshot(dict(income_paise=6500000, expenses_paise=5500000,
        savings_paise=3000000, investments_paise=0, debt_balance_paise=0, monthly_debt_payment_paise=0)).to_dict()
    historical["available_contribution_paise"] = capacity
    if capacity == "missing":
        historical.pop("available_contribution_paise")
    results = {"summary": {"executive_summary": UNSAFE, "quick_wins": [UNSAFE],
                "top_priorities": [{"action": UNSAFE}], "personalized_message": UNSAFE},
        "optimizer": {"optimization_opportunities": [{"action": UNSAFE, "potential_saving": 1234}]},
        "investment": {"emergency_fund_status": {"action": UNSAFE}, "key_advice": UNSAFE,
                       "monthly_sip_plan": [{"instrument": "Equity", "monthly_amount": 5000}]}}
    results = json.loads(json.dumps(results).replace(UNSAFE, instruction))
    now = datetime.utcnow()
    record_id = str(uuid.uuid4())
    with client.session_factory() as db:
        db.add(Analysis(id=record_id, user_id=owner, kind="full", status="complete", profile_revision=1,
            rule_version="legacy", snapshot=historical, results=results, section_status={}, completed_at=now))
        # A newer positive-capacity section must never authorize old sections.
        db.add(Analysis(id=str(uuid.uuid4()), user_id=owner, kind="health", status="complete", profile_revision=1,
            rule_version="legacy", snapshot={**historical, "available_contribution_paise": 1000000},
            results={"health": {"overall_score": 60}}, section_status={}, completed_at=now + timedelta(seconds=1)))
        db.commit()
    body = client.get("/analysis/last", headers=headers).json()
    assert instruction not in json.dumps(body["results"])
    assert body["results"]["investment"]["monthly_sip_plan"] == []
    assert body["results"]["optimizer"]["optimization_opportunities"][0]["potential_saving"] == 1234
    assert body["section_status"]["_meta"]["summary"]["analysis_id"] == record_id
    with client.session_factory() as db:
        assert db.get(Analysis, record_id).results == results


@pytest.mark.parametrize("current_mode", ["zero", "unknown", "absent"])
def test_current_ineligibility_withholds_historical_positive_capacity(client, current_mode):
    headers, owner = account(client, current_mode)
    record_id = str(uuid.uuid4())
    original = {"summary": {"executive_summary": UNSAFE}}
    with client.session_factory() as db:
        db.add(Analysis(id=record_id, user_id=owner, kind="summary", status="complete", profile_revision=1,
            rule_version="legacy", snapshot={"available_contribution_paise": 1000000},
            results=original, section_status={}, completed_at=datetime.utcnow()))
        db.commit()
    body = client.get("/analysis/last", headers=headers).json()
    assert UNSAFE not in json.dumps(body["results"])
    assert body["section_status"]["_meta"]["summary"]["publication"]["status"] == "withheld"
    with client.session_factory() as db:
        assert db.get(Analysis, record_id).results == original


@pytest.mark.parametrize("section", ["summary", "optimizer", "investment"])
@pytest.mark.parametrize("instruction", [UNSAFE, "Continue your monthly SIP."])
def test_new_analysis_guards_summary_optimizer_and_emergency_narrative(client, monkeypatch, section, instruction):
    headers, _ = account(client)
    from agents.graph_executor import GraphExecutor
    monkeypatch.setattr(GraphExecutor, "execute_single", lambda *args: {"results": {section: {
        "executive_summary": instruction, "quick_wins": [instruction],
        "optimization_opportunities": [{"action": instruction}],
        "emergency_fund_status": {"action": instruction}}}})
    response = client.post("/analysis", headers=headers, json={"analysis_type": section})
    assert response.status_code == 200, response.text
    assert instruction not in json.dumps(response.json()["results"])
