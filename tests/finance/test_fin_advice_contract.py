"""Fictional FIN review regressions; no provider calls or live databases."""
import json
from decimal import Decimal

import pytest

from backend.services.output_guard import enforce, narrative_violation
from engines.cashflow import build_snapshot
from engines.investment_engine import InvestmentEngine


def profile(income):
    return dict(age=30, employment_type="salaried", risk_tolerance="moderate",
                investment_horizon="long", monthly_income=income, monthly_expenses=55000,
                monthly_debt_payment=0, existing_savings=30000, existing_investments=0,
                existing_debts=0, credit_score=None, financial_goals=["retirement"],
                available_monthly_contribution=0)


def snapshot(income):
    return build_snapshot(dict(income_paise=income * 100, expenses_paise=5500000,
                               savings_paise=3000000, investments_paise=0,
                               debt_balance_paise=0, monthly_debt_payment_paise=0,
                               credit_score=None))


@pytest.mark.parametrize("income,reserve,shortfall", [(45000, 0, 10000), (65000, 10000, 0)])
def test_reproduction_reserve_and_contribution(income, reserve, shortfall):
    snap = snapshot(income)
    assert snap.surplus_paise == (income - 55000) * 100
    assert snap.shortfall_paise == shortfall * 100
    assert snap.emergency_target_paise == 33000000
    assert snap.emergency_gap_paise == 30000000
    assert snap.reserve_funding_paise == reserve * 100
    assert snap.available_contribution_paise == 0
    assert snap.credit_score is None


@pytest.mark.parametrize("income", [45000, 65000])
@pytest.mark.parametrize("source,field", [
    ("investment", "key_advice"), ("investment", "tips"),
    ("health", "priority_actions"), ("optimizer", "optimization_opportunities"),
    ("simulation", "key_insight"), ("summary", "quick_wins"),
    ("credit", "strategy_note"),
])
def test_zero_contribution_suppresses_every_output_source(income, source, field):
    instruction = "Start SIP immediately. Step up 10% every year."
    value = [instruction] if field in {"tips", "priority_actions", "optimization_opportunities", "quick_wins"} else instruction
    results, _, _ = enforce({source: {field: value}}, {}, snapshot(income), profile(income), {})
    assert "Start SIP immediately" not in json.dumps(results)
    assert "Step up 10%" not in json.dumps(results)
    assert "invest" in json.dumps(results).lower()


@pytest.mark.parametrize("instruction", [
    "Start SIP immediately", "Begin a monthly investment", "Buy equity now",
    "Invest your surplus", "Increase your SIP each year", "Step up 10% every year",
    "You should allocate money to gold", "Put money into an index fund",
    "Continue your monthly SIP.", "Resume your monthly SIP.", "Restart investing now.",
    "Maintain your monthly investments.", "Keep investing in equity.",
    "Carry on with your SIP.", "Top up your equity fund.", "Invest-now in gold.",
    "Renew your SIP.", "Keep your SIP running.", "Proceed with monthly investments.",
])
def test_chat_guard_rejects_unaffordable_instructions_without_amount(instruction):
    assert narrative_violation(instruction, set(), snapshot(65000), check_amounts=False) == "recommends_unaffordable_contribution"


def test_chat_guard_allows_negative_or_conditional_explanation():
    for text in ["Do not start a SIP now.", "There is nothing left to invest this month.",
                 "Do not continue your SIP.", "Pause monthly investments.",
                 "Close the shortfall before starting new investments."]:
        assert narrative_violation(text, set(), snapshot(45000), check_amounts=False) is None


@pytest.mark.parametrize("response", ["provider-outage", "invalid-json", '{"key_advice":"Start SIP immediately"}'])
def test_investment_agent_provider_parser_and_model_share_constraints(monkeypatch, response):
    import agents.investment_agent as agent
    def model(**kwargs):
        if response == "provider-outage":
            raise RuntimeError("fictional outage")
        return response
    monkeypatch.setattr(agent, "call_llm", model)
    monkeypatch.setattr(agent, "build_investment_context", lambda p: "")
    monkeypatch.setattr(agent, "build_stock_context", lambda p: "")
    result = agent.run_investment_agent(profile(65000))
    assert "start sip immediately" not in json.dumps(result).lower()
    assert "target retirement corpus" not in json.dumps(result).lower()
    assert result["monthly_sip_plan"] == []
    assert result["retirement"]["status"] == "unavailable"
    assert "retirement_age" in result["retirement"]["missing_inputs"]
    assert result["projected_corpus_10yr"] is None


def test_guard_omits_model_projection_and_retirement_target():
    results, _, _ = enforce({"investment": {
        "key_advice": "Target retirement corpus: Rs 9,47,67,604",
        "retirement_corpus": 94767604, "projected_corpus_10yr": 999999,
    }, "simulation": {"optimized_trajectory": {"retirement_corpus": 999999},
                       "goal_feasibility": [{"target_amount": 30000000}]}},
        {}, snapshot(65000), profile(65000), {})
    assert "94767604" not in json.dumps(results)
    assert "999999" not in json.dumps(results)
    assert "30000000" not in json.dumps(results)
    assert results["investment"]["projected_corpus_10yr"] is None
    assert results["simulation"]["projection"]["status"] == "unavailable"


def test_exact_projection_arithmetic_and_explicit_zero_return():
    engine = InvestmentEngine()
    assert engine.fv_sip(Decimal("100.01"), Decimal("0"), 1) == 1200
    assert engine.fv_lumpsum(Decimal("100.01"), Decimal("0"), 1) == 100
    assert engine.required_sip(Decimal("1200"), Decimal("0"), Decimal("0"), 1) == 100


def test_approved_allocation_fixture_has_only_d05_categories():
    from backend.finance.allocation_sources import synthetic_fixture
    pack, _ = synthetic_fixture("v2")
    assert {asset.asset for asset in pack.assets} == {"cash", "debt", "equity", "gold"}


def test_summary_agent_accepts_unknown_projection_and_does_not_invent_targets(monkeypatch):
    import agents.summary_agent as agent
    monkeypatch.setattr(agent, "call_llm", lambda **kw: (_ for _ in ()).throw(RuntimeError("fictional outage")))
    monkeypatch.setattr(agent, "build_summary_context", lambda **kw: "")
    result = agent.run_summary_agent(profile(65000), {"investment": {
        "projected_corpus_5yr": None, "projected_corpus_10yr": None, "projected_corpus_20yr": None}})
    assert "invest Rs" not in json.dumps(result)
    assert result["key_numbers"]["projected_corpus_10yr"] is None


def test_simulation_agent_does_not_invent_goal_targets_or_return_rates():
    from agents.simulation_agent import run_simulation_agent
    result = run_simulation_agent(profile(65000), {"total_monthly_investment": 0})
    assert result["projection"]["status"] == "unavailable"
    assert result["current_trajectory"] is None
    assert result["optimized_trajectory"] is None
    assert result["goal_feasibility"] == []


@pytest.mark.parametrize("income", [45000, 65000])
def test_scenario_analysis_saved_results_and_chat_agree(client, monkeypatch, income):
    from uuid import uuid4
    from tests.finance.test_analysis_api import user
    from tests.api.test_chat import sse
    import backend.services.chat_service as chat
    headers, _ = user(client)
    data = profile(income)
    data.pop("available_monthly_contribution")
    assert client.post("/profile", headers=headers, json=data).status_code == 200
    assert client.post("/privacy/consents", headers=headers, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"}).status_code == 201
    response = client.post("/analysis", headers=headers, json={"analysis_type": "full"})
    assert response.status_code == 200, response.text
    analysis = response.json()
    assert analysis["snapshot"]["available_contribution_paise"] == 0
    assert analysis["snapshot"]["credit_score"] is None
    assert analysis["results"]["investment"]["monthly_sip_plan"] == []
    assert analysis["results"]["investment"]["projected_corpus_10yr"] is None
    assert analysis["results"]["summary"]["key_numbers"]["recommended_sip"] == 0
    last = client.get("/analysis/last", headers=headers).json()
    assert last["snapshot"] == analysis["snapshot"]
    assert "start sip immediately" not in json.dumps(last).lower()
    monkeypatch.setattr(chat, "call_llm", lambda **kw: "Start SIP immediately")
    reply = client.post("/chat", headers=headers, json={"message": "What next?", "client_message_id": uuid4().hex}).json()
    assert reply["status"] == "degraded"
    assert "start sip immediately" not in reply["reply"].lower()
    monkeypatch.setattr(chat, "stream_llm", lambda **kw: iter(["Start SIP ", "immediately"]))
    events = sse(client.post("/chat/stream", headers=headers,
                            json={"message": "What next?", "client_message_id": uuid4().hex}))
    assert events[-1]["status"] == "degraded" and events[-1]["replace"]
    assert "start sip immediately" not in events[-1]["full_reply"].lower()


@pytest.mark.parametrize("text", [
    "Do not delay, start SIP immediately.",
    "Once a month, buy gold now.",
    "No surplus is available, but begin investing today.",
    "Before reviewing your budget, invest in equity.",
    "Increase your monthly contribution.",
    "Open a SIP now.",
    "Set up automatic monthly investments.",
])
def test_negation_or_timing_word_does_not_bypass_zero_capacity(text):
    assert narrative_violation(text, set(), snapshot(65000), check_amounts=False) == "recommends_unaffordable_contribution"


@pytest.mark.parametrize("text", [
    "Target retirement corpus: Rs 65,000",
    "Your retirement target is Rs 65,000",
    "You can build Rs 65,000 in 10 years.",
])
def test_chat_rejects_unsupported_projection_even_when_amount_is_allowed(text):
    assert narrative_violation(text, {65000}, snapshot(65000)) == "unsupported_projection"


def test_complete_projection_inputs_do_not_override_independent_d05_gate():
    from engines.advice import projection_availability
    supplied = dict(retirement_age=60, retirement_monthly_expenses=55000, inflation_rate="6",
                    withdrawal_rate="4", projection_annual_return="10",
                    projection_assumption_version="fictional-unvalidated-v1")
    status = projection_availability({**profile(65000), **supplied})
    assert status["status"] == "gated"
    assert status["missing_inputs"] == []
    assert status["assumption_status"] == "not_validated"


def test_investment_agent_does_not_supply_invented_projections_to_model(monkeypatch):
    import agents.investment_agent as agent
    def unsupported(*args, **kwargs):
        pytest.fail("Public agent must not calculate an unsupported projection")
    monkeypatch.setattr(agent.InvestmentEngine, "retirement_corpus_needed", unsupported)
    monkeypatch.setattr(agent.InvestmentEngine, "project_both_trajectories", unsupported)
    monkeypatch.setattr(agent, "build_investment_context", lambda p: "")
    monkeypatch.setattr(agent, "build_stock_context", lambda p: "")
    monkeypatch.setattr(agent, "call_llm", lambda **kw: '{}')
    result = agent.run_investment_agent(profile(65000))
    assert result["projected_corpus_10yr"] is None


@pytest.mark.parametrize("response", ["invalid-json", '{"quick_wins":["Start SIP immediately"]}'])
def test_summary_direct_success_and_parser_fallback_obey_capacity(monkeypatch, response):
    import agents.summary_agent as agent
    monkeypatch.setattr(agent, "call_llm", lambda **kw: response)
    monkeypatch.setattr(agent, "build_summary_context", lambda **kw: "")
    result = agent.run_summary_agent(profile(65000), {"investment": {}})
    assert "start sip immediately" not in json.dumps(result).lower()
    assert "build Rs" not in json.dumps(result)


def test_unknown_contribution_suppresses_instructions_and_keeps_null_capacity():
    snap = snapshot(65000)
    snap.available_contribution_paise = None
    snap.contribution_status = "unavailable"
    snap.contribution_reason = "Confirm missing obligations before calculating investment capacity."
    result, _, _ = enforce({"investment": {"key_advice": "Start SIP immediately"}}, {}, snap, profile(65000), {})
    assert result["investment"]["contribution"]["available_monthly_paise"] is None
    assert result["investment"]["monthly_sip_plan"] == []
    assert result["investment"]["key_advice"] == snap.contribution_reason


@pytest.mark.parametrize("risk", ["low", "moderate", "high", "very_high"])
def test_risk_advice_never_implies_permitted_crypto_allocation(risk):
    from engines.risk_engine import RiskEngine
    result = RiskEngine().get_suitable_instruments(risk)
    assert not any(word in json.dumps(result["suitable"]).lower() for word in ("crypto", "bitcoin"))
    assert not any("crypto above" in item.lower() for item in result["avoid"])


def test_direct_engine_uses_shared_capacity_including_debt_payment():
    data = {**profile(65000), "existing_savings": 330000, "existing_debts": 100000,
            "monthly_debt_payment": 9000}
    data.pop("available_monthly_contribution")
    plan = InvestmentEngine().build_sip_plan(data, {"equity": 60, "debt": 30, "gold": 10})
    assert plan["total_sip"] == 900  # (65000 - 55000 - 9000) * 90%


def test_investment_fallback_accepts_exact_decimal_balances(monkeypatch):
    import agents.investment_agent as agent
    data = {**profile(65000), "existing_savings": Decimal("11824657.01"),
            "monthly_expenses": Decimal("55000.00"), "available_monthly_contribution": 9000,
            "risk_tolerance": "high"}
    monkeypatch.setattr(agent, "call_llm", lambda **kw: (_ for _ in ()).throw(RuntimeError("fictional outage")))
    monkeypatch.setattr(agent, "build_investment_context", lambda p: "")
    monkeypatch.setattr(agent, "build_stock_context", lambda p: "")
    result = agent.run_investment_agent(data)
    assert result["total_monthly_investment"] == 9000
    assert all(isinstance(row["amount"], int) for row in result["lumpsum_suggestions"])


def test_exact_scenario_money_uses_indian_grouping():
    from backend.core.money import format_inr
    assert format_inr(1182465700).replace("Rs ", "₹") == "₹1,18,24,657"
    assert format_inr(snapshot(45000).shortfall_paise).replace("Rs ", "₹") == "₹10,000"
    assert format_inr(snapshot(65000).emergency_gap_paise).replace("Rs ", "₹") == "₹3,00,000"


def test_unsupported_legacy_crypto_split_is_withheld_without_redistribution():
    from engines.advice import constrain_investment_output
    data = {**profile(65000), "available_monthly_contribution": 10000}
    allocation = {"equity": 74, "debt": 16, "gold": 8, "crypto": 2}
    plan = InvestmentEngine().build_sip_plan(data, allocation)
    assert plan["total_sip"] == 0 and plan["sip_plan"] == []
    result = constrain_investment_output({"portfolio_allocation": allocation,
                                         "key_advice": "Start investing now"}, data)
    assert result["portfolio_allocation"] == {}
    assert result["allocation_status"]["status"] == "gated"
    assert result["allocation_status"]["unsupported_asset_classes"] == ["crypto"]
    assert result["monthly_sip_plan"] == []
    assert allocation == {"equity": 74, "debt": 16, "gold": 8, "crypto": 2}


def test_zero_capacity_does_not_publish_an_allocation_chart():
    from engines.advice import constrain_investment_output
    result = constrain_investment_output({"portfolio_allocation": {"equity": 62, "debt": 28, "gold": 10, "crypto": 0}}, profile(65000))
    assert result["portfolio_allocation"] == {}


@pytest.mark.parametrize("response", ["invalid-json", "{}"])
def test_high_capacity_profile_cannot_publish_unsupported_legacy_crypto(monkeypatch, response):
    import agents.investment_agent as agent
    data = {**profile(150000), "monthly_expenses": 40000, "existing_savings": 300000,
            "available_monthly_contribution": 99000}
    monkeypatch.setattr(agent, "call_llm", lambda **kw: response)
    monkeypatch.setattr(agent, "build_investment_context", lambda p: "")
    monkeypatch.setattr(agent, "build_stock_context", lambda p: "")
    result = agent.run_investment_agent(data)
    assert result["allocation_status"]["status"] == "gated"
    assert result["portfolio_allocation"] == {}
    assert result["total_monthly_investment"] == 0
    assert result["monthly_sip_plan"] == []
    assert result["stock_recommendations"] == []
