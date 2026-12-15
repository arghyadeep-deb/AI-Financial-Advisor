"""Advisor never calls a SIP, fund or stock safe, guaranteed or risk-free (15 Dec 2026 live check: the chat
said "Invest ₹2,099 each month in a diversified SIP or other safe instrument"). Investments can lose value;
"safe to invest" as the name of the monthly amount stays."""
import uuid

import pytest

import backend.services.chat_service as cs
from backend.services.output_guard import drop_safe_claims, enforce, invest_line, safe_claim_problems
from engines.cashflow import build_snapshot

PW = "Correct-Horse-9"
BASE = {"age": 30, "employment_type": "salaried", "monthly_income": 85000, "monthly_expenses": 52000,
        "existing_savings": 40000, "existing_investments": 150000, "existing_debts": 600000,
        "monthly_debt_payment": 8000, "risk_tolerance": "moderate", "investment_horizon": "long"}
QUESTION = "How much should I put in my emergency fund and how much should I invest each month?"
LIVE = ("Put ₹22,667 each month into your emergency-fund top-up. Invest ₹2,099 each month in a diversified SIP "
        "or other safe instrument. Next step: set up an automatic transfer of ₹22,667 to your emergency-fund "
        "account and another of ₹2,099 to your investment account this month.")


def _snap():
    return build_snapshot(dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
                               investments_paise=15000000, debt_balance_paise=600000_00,
                               monthly_debt_payment_paise=800000, credit_score=750))


REWORDED = [
    ("Invest ₹2,099 each month in a diversified SIP or other safe instrument.",
     "Invest ₹2,099 each month in a diversified SIP or other suitable instrument."),
    ("An index fund SIP is a safe bet for beginners.", "An index fund SIP is a suitable option for beginners."),
    ("Index funds are a risk-free way to invest.", "Index funds are a suitable way to invest."),
    ("Start a ₹2,099 SIP in a mutual fund, which is completely safe.", "Start a ₹2,099 SIP in a mutual fund."),
    ("ELSS funds give guaranteed returns and save tax.", "ELSS funds give returns that can go up or down and save tax."),
]
DROPPED = [
    "Mutual funds are safe over the long run.",
    "Equity SIPs are 100% safe if you hold for 10 years.",
    "You won't lose money in an index fund if you stay invested.",
    "There is no risk in a large-cap SIP.",
    "This SIP guarantees good growth.",
    "Stocks are guaranteed to grow over time.",
]
KEPT = [
    "After the emergency-fund top-up, ₹2,099 a month is safe to invest.",
    "Invest ₹2,099 a month. That is the amount Advisor works out as safe after your EMIs and the emergency-fund top-up.",
    "Mutual fund returns are not guaranteed, and the value can fall.",
    "Keep your emergency fund safe in a savings account you can reach within a day.",
    "PPF is government-backed and safe; the rate is set each quarter.",
    "A fixed deposit gives fixed returns.",
    "Your credit score is in the Good band.",
    "Avoid: Capital Guaranteed Products",
    "Index funds are not risk-free; their value can fall.",
]


@pytest.mark.parametrize("before,after", REWORDED)
def test_safe_wording_is_reworded(before, after):
    assert safe_claim_problems(before)
    assert drop_safe_claims(before) == after


@pytest.mark.parametrize("text", DROPPED)
def test_safe_claim_sentences_are_dropped(text):
    assert safe_claim_problems(text)
    assert drop_safe_claims(f"Invest ₹2,099 a month. {text}") == "Invest ₹2,099 a month."


@pytest.mark.parametrize("text", KEPT)
def test_other_text_is_left_alone(text):
    assert safe_claim_problems(text) == []
    assert drop_safe_claims(text) is text


def test_dropped_invest_amount_is_replaced_by_the_apps_line_and_lists_keep_their_shape():
    snap = _snap()
    out = drop_safe_claims("Put ₹22,667 into your emergency fund. Invest ₹2,099 in an equity SIP, it is risk-free "
                           "and safe.", snap)
    assert out.startswith("Put ₹22,667 into your emergency fund.") and invest_line(snap) in out
    listed = "Your plan:\n- Invest ₹2,099 in a safe fund.\n- Mutual funds are safe.\n- Review it every year."
    assert drop_safe_claims(listed, snap) == "Your plan:\n- Invest ₹2,099 in a suitable fund.\n- Review it every year."


def test_live_reply_is_reworded_and_no_engine_text_calls_an_investment_safe():
    snap = _snap()
    out = drop_safe_claims(LIVE, snap)
    assert "safe instrument" not in out and "other suitable instrument" in out and out.count("2,099") == 2
    from engines.investment_engine import InvestmentEngine  # noqa: F401  (import check)
    import engines.investment_engine as ie
    assert "7.1% guaranteed" not in open(ie.__file__, encoding="utf-8").read()


def test_analysis_sections_are_scrubbed():
    snap = _snap()
    profile = dict(age=30, employment_type="salaried", risk_tolerance="moderate", investment_horizon="long",
                   monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
                   existing_savings=40000, existing_investments=150000, existing_debts=600000,
                   credit_score=750, available_monthly_contribution=2099)
    health = {"priority_actions": ["Mutual funds are a safe investment for long-term growth.",
                                   "Review your subscriptions every quarter."]}
    results, _, _ = enforce({"health": health}, {}, snap, profile, {"overall_score": 61, "grade": "B"})
    text = str(results["health"])
    assert "safe investment" not in text
    assert "Review your subscriptions every quarter." in text
    from backend.services.output_guard import _scrub_safe_claims
    nested = {"summary": {"quick_wins": ["Mutual funds are safe.", "Start a safe SIP of ₹2,099."],
                          "message": "Index funds are a safe bet. Keep going."}, "score": 61}
    assert _scrub_safe_claims(nested, snap) == {
        "summary": {"quick_wins": ["Start a suitable SIP of ₹2,099."], "message": "Index funds are a suitable option. Keep going."},
        "score": 61}


def user(client):
    b = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"s-{uuid.uuid4().hex[:8]}@example.com",
                                          "full_name": "Safe Check", "password": PW}).json()
    h = {"Authorization": f"Bearer {b['access_token']}"}
    assert client.post("/profile", json=BASE, headers=h).status_code in (200, 201)
    assert client.post("/privacy/consents", headers=h, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"}).status_code == 201
    return h


def test_chat_reply_from_the_live_check_is_reworded(client, monkeypatch):
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return LIVE
    monkeypatch.setattr(cs, "call_llm", fake)
    h = user(client)
    out = client.post("/chat", json={"message": QUESTION}, headers=h).json()
    assert "safe instrument" not in out["reply"] and "suitable instrument" in out["reply"]
    assert "22,667" in out["reply"] and "2,099" in out["reply"]
    assert "Never call a SIP, fund, stock or any investment safe" in seen["system_prompt"]


def test_stream_reply_is_reworded(client, monkeypatch):
    monkeypatch.setattr(cs, "stream_llm", lambda **kw: iter([LIVE[:80], LIVE[80:]]))
    h = user(client)
    body = client.post("/chat/stream", json={"message": QUESTION}, headers=h).text
    final = body.split('"done"')[-1]
    assert "safe instrument" not in final and "suitable instrument" in final


def test_old_stored_reply_is_shown_reworded():
    svc = cs.ChatService.__new__(cs.ChatService)
    svc._validate = lambda content, snap: None
    view = svc.publication_view(LIVE, _snap())
    assert "suitable instrument" in view["content"] and view["publication"]["reworded"] == "safe_investment_claim"
    view = svc.publication_view("Mutual funds are safe.", _snap())
    assert view["publication"]["status"] == "withheld"
