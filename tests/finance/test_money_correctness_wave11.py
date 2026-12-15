"""SOL-W11 synthetic advice/publication regressions; no financial policy changes."""
from dataclasses import replace
from decimal import Decimal

import pytest

from backend.core.money import format_inr, rupees_to_paise
from backend.services.output_guard import enforce, saved_section_view
from engines.advice import ContributionEligibility, constrain_investment_output
from engines.cashflow import build_snapshot
from engines.investment_engine import InvestmentEngine


def profile(income=65000):
    return dict(age=30, employment_type="salaried", risk_tolerance="moderate",
                investment_horizon="long", monthly_income=income, monthly_expenses=55000,
                monthly_debt_payment=0, existing_savings=30000, existing_investments=0,
                existing_debts=0, credit_score=None, financial_goals=["retirement"])


def snapshot(capacity=1000000):
    return replace(build_snapshot(dict(income_paise=6500000, expenses_paise=5500000,
                                       savings_paise=33000000, investments_paise=0,
                                       debt_balance_paise=0, monthly_debt_payment_paise=0)),
                   available_contribution_paise=capacity,
                   contribution_status="unavailable" if capacity is None else "available")


@pytest.mark.parametrize("cached", [False, True])
def test_projection_claim_before_amount_is_withheld_with_positive_capacity(cached):
    claim = "At retirement, you will have Rs 1,18,24,657."
    original = {"key_insight": claim, "projected_wealth": 11824657}
    if cached:
        result = saved_section_view("summary", original, ContributionEligibility(1000000, "Known capacity"))
    else:
        result, _, _ = enforce({"summary": original}, {}, snapshot(), profile(), {})
        result = result["summary"]
    assert claim not in str(result)
    assert result.get("projected_wealth") is None
    assert "retirement_age" in result["projection"]["missing_inputs"]
    assert original["key_insight"] == claim  # presentation must not rewrite cached evidence


@pytest.mark.parametrize("capacity", [None, 0, 1000000])
def test_null_sip_total_stays_unknown_in_fresh_guard(capacity):
    results, _, _ = enforce({"investment": {"total_monthly_investment": None}, "summary": {}},
                            {}, snapshot(capacity), profile(), {})
    assert results["investment"]["total_monthly_investment"] is None
    assert results["investment"]["monthly_sip_plan"] == []
    assert results["summary"]["key_numbers"]["recommended_sip"] is None


@pytest.mark.parametrize("section,field", [("investment", "total_monthly_investment"),
                                          ("summary", "recommended_sip")])
def test_cached_null_sip_stays_unknown_even_with_zero_capacity(section, field):
    original = {field: None} if section == "investment" else {"key_numbers": {field: None}}
    result = saved_section_view(section, original, ContributionEligibility(0, "No capacity"))
    value = result if section == "investment" else result["key_numbers"]
    assert value[field] is None


def test_unknown_capacity_stays_null_in_direct_investment_publication():
    result = constrain_investment_output({}, {"available_monthly_contribution": None})
    assert result["total_monthly_investment"] is None
    assert result["monthly_sip_plan"] == []


def test_allocation_gate_does_not_change_unknown_capacity_to_zero():
    result = constrain_investment_output({"portfolio_allocation": {"crypto": 2}},
                                         {"available_monthly_contribution": None})
    assert result["allocation_status"]["status"] == "gated"
    assert result["total_monthly_investment"] is None


def test_direct_summary_without_snapshot_keeps_unknown_sip(monkeypatch):
    import agents.summary_agent as agent
    monkeypatch.setattr(agent, "call_llm", lambda **kw: "invalid-json")
    data = {**profile(), "existing_savings": None, "available_monthly_contribution": None}
    result = agent.run_summary_agent(data, {"investment": {"total_monthly_investment": None}})
    assert result["key_numbers"]["recommended_sip"] is None


def test_direct_investment_agent_keeps_unknown_capacity(monkeypatch):
    import agents.investment_agent as agent
    monkeypatch.setattr(agent, "call_llm", lambda **kw: "{}")
    monkeypatch.setattr(agent, "build_investment_context", lambda p: "")
    monkeypatch.setattr(agent, "build_stock_context", lambda p: "")
    result = agent.run_investment_agent({**profile(), "available_monthly_contribution": None})
    assert result["total_monthly_investment"] is None
    assert result["monthly_sip_plan"] == []


@pytest.mark.parametrize("name", ["optimizer", "rebalance"])
def test_advice_consumers_withhold_actions_for_unknown_sip(monkeypatch, name):
    import importlib
    module = importlib.import_module(f"agents.{name}_agent")
    monkeypatch.setattr(module, "call_llm", lambda **kw: pytest.fail("Unknown SIP cannot authorize new advice"))
    args = [profile(), {"total_monthly_investment": None}]
    if name == "optimizer":
        args.append({})
    result = getattr(module, f"run_{name}_agent")(*args)
    assert result["status"] == "unavailable"
    assert result["missing_inputs"] == ["total_monthly_investment"]
    assert result.get("optimization_opportunities", []) == []
    assert result.get("rebalancing_actions", []) == []


def test_unknown_capacity_stays_null_in_direct_plan():
    result = InvestmentEngine().build_sip_plan({"available_monthly_contribution": None},
                                              {"equity": 60, "debt": 30, "gold": 10})
    assert result["total_sip"] is None
    assert result["investable"] is None
    assert result["sip_plan"] == []


@pytest.mark.parametrize("capacity", [1000000, 101])
def test_fractional_rupee_rows_conserve_exact_paise_in_guard(capacity):
    # Moderate risk shows no split in the pilot (commit 7ff222f), so use a level that keeps one.
    results, _, _ = enforce({"investment": {"monthly_sip_plan": [
        {"category": "Equity", "monthly_amount": "1.01"},
        {"category": "Debt", "monthly_amount": "1.01"},
        {"category": "Gold", "monthly_amount": "1.01"},
    ]}}, {}, snapshot(capacity), {**profile(), "risk_tolerance": "high"}, {})
    inv = results["investment"]
    amounts = [rupees_to_paise(row["monthly_amount"]) for row in inv["monthly_sip_plan"]]
    expected = [101, 101, 101] if capacity > 303 else [34, 34, 33]
    assert amounts == expected
    assert sum(amounts) == rupees_to_paise(inv["total_monthly_investment"])


def test_fractional_paise_proposal_is_withheld_not_rounded_to_money():
    results, _, _ = enforce({"investment": {"monthly_sip_plan": [
        {"monthly_amount": 0.3333333333333333}]}}, {}, snapshot(), profile(), {})
    assert results["investment"]["monthly_sip_plan"] == []
    assert results["investment"]["total_monthly_investment"] is None


@pytest.mark.parametrize("income,signed,reserve,shortfall", [
    (45000, "-Rs 10,000", "Rs 0", "Rs 10,000"),
    (65000, "Rs 10,000", "Rs 10,000", "Rs 0"),
])
def test_reproduction_money_strings_and_reserve_rule(income, signed, reserve, shortfall):
    from engines.advice import snapshot_from_profile
    snap = snapshot_from_profile(profile(income))
    assert format_inr(snap.income_paise) == f"Rs {income:,}"
    assert format_inr(snap.expenses_paise) == "Rs 55,000"
    assert format_inr(snap.surplus_paise) == signed
    assert format_inr(snap.shortfall_paise) == shortfall
    assert format_inr(snap.reserve_funding_paise) == reserve
    assert format_inr(snap.emergency_target_paise) == "Rs 3,30,000"
    assert format_inr(snap.emergency_gap_paise) == "Rs 3,00,000"
    assert format_inr(snap.available_contribution_paise) == "Rs 0"
    assert snap.credit_score is None
    assert format_inr(1182465700) == "Rs 1,18,24,657"


def test_explicit_none_capacity_is_zero():
    result = constrain_investment_output({}, {"available_monthly_contribution": Decimal("0.00")})
    assert result["total_monthly_investment"] == 0
    assert result["monthly_sip_plan"] == []


def test_legacy_fresh_simulation_has_unavailable_provenance():
    results, sections, status = enforce({"simulation": {"key_insight": "An old forecast"}},
                                         {}, snapshot(), profile(), {})
    assert results["simulation"]["projection"]["status"] == "unavailable"
    assert sections["simulation"]["source"] == "unavailable"
    assert status == "degraded"
