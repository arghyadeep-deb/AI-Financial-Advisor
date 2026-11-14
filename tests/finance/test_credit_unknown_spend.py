"""Synthetic credit regressions: missing spend cannot become a zero estimate."""
from decimal import Decimal

import pytest

from agents.credit_agent import run_credit_agent
from engines.reward_engine import RewardEngine
from rag.rag_pipeline import build_credit_card_context
from rag.retriever import retrieve_credit_cards


@pytest.mark.parametrize("spend", [{}, {"monthly_credit_spend": None}])
def test_unknown_credit_spend_withholds_cards_and_context_estimates(spend):
    profile = {"monthly_income": 65000, **spend}
    assert retrieve_credit_cards(profile) == []
    context = build_credit_card_context(profile).lower()
    assert "unknown" in context and "monthly_credit_spend" in context
    assert "withheld" in context
    assert "rs 0" not in context


@pytest.mark.parametrize("spend", [{}, {"monthly_credit_spend": None}])
def test_unknown_credit_spend_skips_model_and_explains_unavailability(monkeypatch, spend):
    def forbidden(**kwargs):
        pytest.fail("Unknown spend must be withheld before calling a model")

    monkeypatch.setattr("agents.credit_agent.call_llm", forbidden)
    result = run_credit_agent({"monthly_income": 65000, **spend})
    assert result["recommendations"] == []
    assert result["status"] == "unavailable"
    assert result["reason_code"] == "monthly_credit_spend_unknown"
    assert result["missing_inputs"] == ["monthly_credit_spend"]
    assert "unknown" in result["reason"].lower()
    assert result["reward_estimates"]["annual_reward_earned"] is None
    assert result["reward_estimates"]["net_savings"] is None


def test_unknown_reward_spend_preserves_fee_facts_without_fabricating_estimates():
    result = RewardEngine().calculate_nry(
        {"annual_fee": 500, "base_reward_rate": 1}, None, [])
    assert result["status"] == "unavailable"
    assert result["reason_code"] == "monthly_credit_spend_unknown"
    assert result["annual_fee"] == 500
    for key in ("nry_percent", "annual_reward_earned", "net_savings", "redemption_cost"):
        assert result[key] is None


@pytest.mark.parametrize("spend", [{}, {"monthly_credit_spend": None}])
def test_unknown_reward_spend_has_no_ranked_comparison(spend):
    assert RewardEngine().compare_cards({"monthly_income": 65000, **spend}) == []


def test_explicit_zero_reward_spend_is_known_and_keeps_fee_cost():
    result = RewardEngine().calculate_nry({"annual_fee": 500}, Decimal("0"), [])
    assert result["annual_reward_earned"] == 0
    assert result["net_savings"] == -500
    assert result.get("status") != "unavailable"
    assert retrieve_credit_cards({"monthly_income": 65000, "monthly_credit_spend": 0})


def test_fractional_reward_spend_uses_exact_decimal_calculation():
    engine = RewardEngine()
    engine.rules = {"fees_and_charges": {"redemption_fee": {"amount": 0}}}
    result = engine.calculate_nry(
        {"annual_fee": 0, "cashback": {"other": 1}, "upi_cashback": 1},
        Decimal("10000.01"), [])
    # 1200.0012 cashback + 360.00036 UPI, rounded at the existing rupee boundary.
    assert result["annual_reward_earned"] == 1560
    assert result["net_savings"] == 1560
    assert result["nry_percent"] == Decimal("1.30")


@pytest.mark.parametrize("kind", ["credit", "full", "summary"])
def test_unknown_spend_api_preserves_reason_facts_and_saved_null(client, kind):
    from tests.finance.test_analysis_api import run, save, user

    headers, _ = user(client)
    save(client, headers, monthly_credit_spend=None)
    result = run(client, headers, kind)
    assert result["status"] == "degraded"
    assert result["success"] is False
    credit = result["results"]["credit"]
    assert credit["status"] == "unavailable"
    assert credit["reason_code"] == "monthly_credit_spend_unknown"
    assert "unknown" in credit["reason"].lower()
    assert credit["recommendations"] == []
    assert credit["reward_estimates"]["annual_reward_earned"] is None
    assert credit["reward_estimates"]["net_savings"] is None
    assert result["snapshot"]["shortfall_paise"] == 1_000_000
    if kind != "credit":
        assert result["results"]["health"]["monthly_shortfall"] == 10000
        assert result["results"]["investment"]["monthly_sip_plan"] == []
        assert result["results"]["summary"]["key_numbers"]["monthly_shortfall"] == 10000
    assert client.get("/profile", headers=headers).json()["monthly_credit_spend"] is None
    last = client.get("/analysis/last", headers=headers).json()
    assert last["results"]["credit"]["reason_code"] == "monthly_credit_spend_unknown"
    assert last["results"]["credit"]["reward_estimates"]["net_savings"] is None
