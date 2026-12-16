"""QA: Portfolio guidance must not contradict the horizon, risk choice or tax regime.

* Short horizon (<3 years): equity <= 10%, large-cap index only, no gold bonds,
  no lock-ins (ELSS, PPF); rest in liquid/short-term debt.
* Low risk: equity <= 20%, large-cap index only (no mid/small cap, no ELSS).
* Saved Tax estimate says the new regime is lower: no ELSS and no 80C/NPS
  deduction pitch; the plan says why.
"""
import json
import re
import uuid

import pytest

from engines.investment_engine import InvestmentEngine, apply_plan_caps, plan_notes, plan_rules

CASH = dict(monthly_income=100000, monthly_expenses=30000, existing_savings=500000,
            existing_investments=0, existing_debts=0, monthly_debt_payment=0)


def plan(**profile):
    p = {**CASH, **profile}
    engine = InvestmentEngine()
    alloc = engine.get_allocation(p)
    return alloc, engine.build_sip_plan(p, alloc)


def names(sip):
    return " | ".join(r["instrument"] for r in sip["sip_plan"])


@pytest.mark.parametrize("age", [22, 30, 40, 50, 60])
@pytest.mark.parametrize("risk", ["low", "high", "very_high"])
def test_short_horizon_caps_equity_at_10_and_drops_lock_ins(age, risk):
    alloc, sip = plan(age=age, risk_tolerance=risk, investment_horizon="short")
    assert alloc["equity"] <= 10 and alloc.get("gold", 0) == 0
    assert sum(v for v in alloc.values()) == pytest.approx(100)
    n = names(sip)
    assert not re.search(r"midcap|mid cap|small|ELSS|PPF|Gold", n, re.I), n
    assert sum(r["monthly_amount"] for r in sip["sip_plan"]) == sip["investable"]   # money conserved
    assert any("under 3 years" in x for x in sip["plan_notes"])


@pytest.mark.parametrize("age", [22, 30, 40, 50, 60])
@pytest.mark.parametrize("horizon", ["medium", "long"])
def test_low_risk_caps_equity_at_20_without_midcaps(age, horizon):
    alloc, sip = plan(age=age, risk_tolerance="low", investment_horizon=horizon)
    assert alloc["equity"] <= 20
    assert not re.search(r"midcap|mid cap|small|ELSS", names(sip), re.I)
    assert sum(r["monthly_amount"] for r in sip["sip_plan"]) == sip["investable"]


def test_qa_case_low_risk_short_horizon_was_56_percent_equity():
    alloc, sip = plan(age=24, risk_tolerance="low", investment_horizon="short")
    assert alloc["equity"] == 10.0 and alloc["debt"] == 90.0
    assert [r["instrument"] for r in sip["sip_plan"]] == [
        "Nifty 50 Index Fund (Direct plan)", "Liquid Fund (Direct plan)"]


def test_declared_low_risk_wins_over_a_bolder_blended_score():
    rules = plan_rules({"risk_tolerance": "moderate", "chosen_risk_tolerance": "low"})
    assert rules["low_risk"] and rules["equity_cap"] == 20 and not rules["midcap_allowed"]


def test_long_horizon_high_risk_is_unchanged():
    alloc, sip = plan(age=24, risk_tolerance="high", investment_horizon="long")
    assert alloc["equity"] > 20
    assert "ELSS" in names(sip) and "Midcap" in names(sip)
    assert sip["plan_notes"] == []


def test_new_regime_drops_elss_and_80c_tax_claims():
    alloc, sip = plan(age=30, risk_tolerance="high", investment_horizon="long", tax_regime="new",
                      tax_regime_saving_rupees=85800)
    assert "ELSS" not in names(sip)
    assert sip["tax_plan"]["section_80C"]["amount"] == 0
    for row in sip["sip_plan"]:
        assert not re.search(r"80C tax saving|maximi[sz]e", row["rationale"], re.I)
    ppf = [r for r in sip["sip_plan"] if r["instrument"].startswith("PPF")]
    assert ppf and "no 80C deduction" in ppf[0]["rationale"]
    note = " ".join(sip["plan_notes"])
    assert "new regime is lower by about Rs 85,800 a year" in note and "no 80C" in note


def test_old_regime_keeps_elss():
    _, sip = plan(age=30, risk_tolerance="high", investment_horizon="long", tax_regime="old")
    assert "ELSS" in names(sip)


def test_caps_move_excess_to_debt_exactly():
    out = apply_plan_caps({"equity": 56.0, "debt": 34.0, "gold": 10.0},
                          {"risk_tolerance": "low", "investment_horizon": "short"})
    assert out == {"equity": 10.0, "debt": 90.0, "gold": 0.0}


def test_plan_notes_empty_without_rules():
    assert plan_notes({"risk_tolerance": "high", "investment_horizon": "long"}) == []


# ── end to end: the guard removes contradicting model wording ──────────────

BASE = {"age": 24, "employment_type": "salaried", "monthly_income": 100000, "monthly_expenses": 30000,
        "existing_savings": 500000, "existing_investments": 0, "existing_debts": 0,
        "monthly_debt_payment": 0, "risk_tolerance": "low", "investment_horizon": "short",
        "financial_goals": []}


def account(client):
    body = client.post("/auth/signup", json={"adult_confirmed": True,
        "email": f"alloc-{uuid.uuid4().hex[:8]}@example.com", "full_name": "Alloc User",
        "password": "Correct-Horse-9"}).json()
    return {"Authorization": f"Bearer {body['access_token']}"}


def _llm_reply():
    return json.dumps({
        "key_advice": ("Prioritise ELSS, PPF and NPS to maximise deductions under Section 80C. "
                       "Add a midcap fund for long-term growth. Keep your emergency fund intact."),
        "lumpsum_suggestions": [{"instrument": "Midcap fund", "amount": 10000, "rationale": "growth"}],
        "disclaimer": "Mutual fund investments are subject to market risks.",
    })


def test_api_low_risk_short_horizon_new_regime_has_no_contradicting_advice(client, monkeypatch):
    import agents.investment_agent as ia
    from backend.services import tax_suggestions_service
    monkeypatch.setattr(ia, "call_llm", lambda **kw: _llm_reply())
    monkeypatch.setattr(tax_suggestions_service, "saved_estimate", lambda db, owner: {
        "status": "estimate", "lower_regime": "new", "difference_old_minus_new_paise": 8_580_000})
    h = account(client)
    assert client.post("/profile", json=BASE, headers=h).status_code == 200
    r = client.post("/analysis", json={"analysis_type": "investment"}, headers=h)
    assert r.status_code == 200, r.text
    inv = r.json()["results"]["investment"]
    assert inv["portfolio_allocation"]["equity"] <= 10
    blob = json.dumps({k: inv.get(k) for k in ("key_advice", "stock_strategy_note", "lumpsum_suggestions",
                                                  "monthly_sip_plan", "stock_recommendations")})
    assert not re.search(r"maximi[sz]e deductions|80C|ELSS|midcap|mid-cap|small cap|PPF|NPS", blob, re.I), blob
    notes = " ".join(inv["plan_notes"])
    assert "under 3 years" in notes and "new regime is lower by about Rs 85,800" in notes


def test_guard_drops_model_sentences_that_contradict_regime_or_horizon():
    from backend.services.output_guard import apply_plan_rules, _summary_plan_rules
    profile = {"risk_tolerance": "low", "investment_horizon": "short", "tax_regime": "new"}
    inv = apply_plan_rules({
        "key_advice": json.loads(_llm_reply())["key_advice"],
        "lumpsum_suggestions": [{"instrument": "Midcap fund", "amount": 1, "rationale": "growth"},
                                {"instrument": "Liquid fund", "amount": 1, "rationale": "parking"}],
        "stock_recommendations": [{"company": "Nifty Midcap 150 Index Fund", "sector": "Midcap Index"}],
    }, profile)
    assert inv["key_advice"] == "Keep your emergency fund intact."
    assert [x["instrument"] for x in inv["lumpsum_suggestions"]] == ["Liquid fund"]
    assert inv["stock_recommendations"] == []
    assert len(inv["plan_notes"]) == 2
    summary = {"executive_summary": "You are on track. Maximise 80C deductions with ELSS.",
               "quick_wins": ["Start an NPS account", "Track spending weekly"],
               "top_priorities": [{"action": "Invest in PPF for tax saving"}, {"action": "Build a reserve"}]}
    _summary_plan_rules(summary, profile)
    assert summary["executive_summary"] == "You are on track."
    assert summary["quick_wins"] == ["Track spending weekly"]
    assert summary["top_priorities"] == [{"action": "Build a reserve"}]


def test_guard_leaves_long_horizon_old_regime_wording_alone():
    from backend.services.output_guard import apply_plan_rules
    text = "Use ELSS for 80C deductions. Add a midcap fund for long-term growth."
    inv = apply_plan_rules({"key_advice": text}, {"risk_tolerance": "high", "investment_horizon": "long"})
    assert inv["key_advice"] == text and inv["plan_notes"] == []
