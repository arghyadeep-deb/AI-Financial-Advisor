"""Chat money answers come from the app's own sums (15 Dec 2026 live check: the chat said to put the
whole ₹2,099 into the emergency fund and close the ₹2,72,000 gap in about 13 months, while the app's
top-up is ₹22,667 a month for about 12 months). The AI may only word the app's figures."""
import uuid

import pytest

import backend.services.chat_service as cs
from backend.services.output_guard import (emergency_fund_line, enforce, invest_line, money_answer_lines,
                                           money_text_problems)
from engines.cashflow import build_snapshot

PW = "Correct-Horse-9"
BASE = {"age": 30, "employment_type": "salaried", "monthly_income": 85000, "monthly_expenses": 52000,
        "existing_savings": 40000, "existing_investments": 150000, "existing_debts": 600000,
        "monthly_debt_payment": 8000, "risk_tolerance": "moderate", "investment_horizon": "long"}
QUESTION = "How much should I keep as emergency fund and how much should I invest each month?"

LIVE_WRONG = ("Your emergency fund is ₹2,72,000 short of the 6-month target. If you put the whole ₹2,099 into a "
              "liquid-saving account, the gap would be closed in about 13 months, then redirect it to SIPs.")
OTHER_WRONG = [
    "Put ₹5,000 a month into your emergency fund until it reaches ₹3,12,000.",
    "Setting aside ₹22,667 a month closes the emergency gap in about 6 months.",
    "Split it: ₹1,000 to your emergency fund and ₹1,099 into an index fund SIP.",
    "At ₹22,667 a month your emergency fund will be full in 2 years.",
    "Use ₹33,000 a month to top up your emergency fund.",
    "Keep ₹2,099 a month in a liquid fund for emergencies.",
]
GOOD = [
    "Set aside ₹22,667 a month for your emergency fund. That closes the ₹2,72,000 gap in about 12 months.",
    "Aim for 6 months of expenses (₹3,12,000) in your emergency fund; you have ₹40,000 saved.",
    "After the emergency-fund top-up, ₹2,099 a month is safe to invest.",
    "Invest ₹2,099 a month in SIPs alongside your ₹22,667 emergency top-up.",
    "Add ₹22,667 a month to the emergency fund for about 12 months.",
]


def _snap():
    return build_snapshot(dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
                               investments_paise=15000000, debt_balance_paise=600000_00,
                               monthly_debt_payment_paise=800000, credit_score=750))


def test_sentence_check_catches_own_sums_and_keeps_the_apps_figures():
    snap = _snap()
    assert snap.reserve_funding_paise == 2266667 and snap.available_contribution_paise // 100 == 2099
    assert money_text_problems(LIVE_WRONG, snap)
    for text in OTHER_WRONG:
        assert money_text_problems(text, snap), text
    for text in GOOD:
        assert money_text_problems(text, snap) == [], text
    for line in money_answer_lines(snap):
        assert money_text_problems(line, snap) == [], line


def user(client):
    b = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"m-{uuid.uuid4().hex[:8]}@example.com",
                                          "full_name": "Money Check", "password": PW}).json()
    h = {"Authorization": f"Bearer {b['access_token']}"}
    assert client.post("/profile", json=BASE, headers=h).status_code in (200, 201)
    assert client.post("/privacy/consents", headers=h, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"}).status_code == 201
    return h


@pytest.mark.parametrize("wrong", [LIVE_WRONG] + OTHER_WRONG)
def test_chat_reply_with_own_sums_gets_the_apps_answer(client, monkeypatch, wrong):
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return wrong
    monkeypatch.setattr(cs, "call_llm", fake)
    h = user(client)
    out = client.post("/chat", json={"message": QUESTION}, headers=h).json()
    reply = out["reply"]
    assert "22,667" in reply and "about 12 months" in reply and "2,099" in reply, reply
    assert "13 months" not in reply and "5,000" not in reply and "1,200" not in reply
    assert out["status"] == "degraded" and out.get("reply_source") == "rules_checks"
    # The prompt hands the AI the app's own sentences and forbids its own sums.
    prompt = seen["system_prompt"]
    assert "=== MONEY ANSWERS" in prompt and "Do no sums of your own" in prompt
    assert emergency_fund_line(_snap()) in prompt


def test_stream_reply_with_own_sums_gets_the_apps_answer(client, monkeypatch):
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter([LIVE_WRONG[:60], LIVE_WRONG[60:]]))
    h = user(client)
    r = client.post("/chat/stream", json={"message": QUESTION}, headers=h)
    assert r.status_code == 200
    body = r.text
    assert "22,667" in body and "about 12 months" in body
    assert "13 months" not in body.split('"done"')[-1]


def test_correct_reply_is_kept_and_a_missing_top_up_is_added(client, monkeypatch):
    good = "Invest ₹2,099 a month. Keep your emergency savings in a liquid fund you can reach quickly."
    monkeypatch.setattr(cs, "call_llm", lambda **kw: good)
    h = user(client)
    out = client.post("/chat", json={"message": QUESTION}, headers=h).json()
    assert out["status"] == "ok"
    assert out["reply"].startswith("Invest ₹2,099 a month.")
    assert emergency_fund_line(_snap()) in out["reply"]


def test_health_step_continue_this_top_up_names_the_top_up():
    snap = _snap()
    health = {"priority_actions": ["Review your subscriptions every quarter."],
              "improvement_areas": [{"area": "Emergency fund", "current": "₹40,000", "target": "₹3,12,000",
                                     "action_steps": ["Continue this top-up for about 12 months to close the "
                                                      "₹2,72,000 gap.", "Keep this money in a savings account you can reach within a day."]}]}
    profile = dict(age=30, employment_type="salaried", risk_tolerance="moderate", investment_horizon="long",
                   monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
                   existing_savings=40000, existing_investments=150000, existing_debts=600000,
                   credit_score=750, available_monthly_contribution=2099)
    results, _, _ = enforce({"health": health}, {}, snap, profile, {"overall_score": 61, "grade": "B"})
    steps = results["health"]["improvement_areas"][0]["action_steps"]
    assert steps[0] == emergency_fund_line(snap) and "22,667" in steps[0]
    assert not any("Continue this top-up" in str(s) for s in steps)
    assert "Keep this money in a savings account you can reach within a day." in steps
    # A step after one that names the top-up may refer back to it.
    health["improvement_areas"][0]["action_steps"] = [
        "Set aside ₹22,667 a month for your emergency fund.", "Continue this top-up for about 12 months."]
    results, _, _ = enforce({"health": health}, {}, snap, profile, {"overall_score": 61, "grade": "B"})
    assert results["health"]["improvement_areas"][0]["action_steps"][1] == "Continue this top-up for about 12 months."
