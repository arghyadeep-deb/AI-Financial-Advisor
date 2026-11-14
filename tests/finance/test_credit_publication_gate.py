"""Card publication contract: a known card spend with positive capacity still publishes no named cards or savings.

Synthetic data only. The review found named matches (IDFC FIRST Select, HDFC Diners Club Privilege, Amazon Pay ICICI)
on a surplus account; card rules and the reward calculation are not validated, so publication stays withheld.
"""
import json

import pytest

from agents.credit_agent import CARD_CALCULATION_VALIDATED, run_credit_agent
from backend.services.output_guard import enforce
from tests.finance.test_fin_advice_contract import profile, snapshot

NAMED_CARDS = ("IDFC FIRST", "HDFC Diners", "Amazon Pay", "ICICI")
POSITIVE_PROFILE = {"monthly_income": 80000, "monthly_expenses": 35000, "monthly_credit_spend": 15000,
                    "credit_score": 750, "age": 28, "employment_type": "salaried"}


def test_validation_flag_is_closed_until_rules_are_validated():
    assert CARD_CALCULATION_VALIDATED is False


def test_positive_capacity_profile_makes_no_model_call_and_publishes_no_cards(monkeypatch):
    def forbidden(**kwargs):
        pytest.fail("Card matches must be withheld before any model call")

    monkeypatch.setattr("agents.credit_agent.call_llm", forbidden)
    result = run_credit_agent(POSITIVE_PROFILE)
    assert result["recommendations"] == []
    assert result["publication"]["status"] == "withheld"
    assert result["reward_estimates"]["annual_reward_earned"] is None
    assert result["reward_estimates"]["net_savings"] is None
    assert "invest" in result["publication"]["reason"].lower()


def test_guard_clears_named_cards_even_when_an_agent_returns_them():
    leaked = {"recommendations": [{"card_name": "IDFC FIRST Select", "estimated_annual_savings": 4200}],
              "reward_estimates": {"annual_reward_earned": 9000, "net_savings": 4200},
              "strategy_note": "Use the IDFC FIRST Select for groceries.", "avoid_pitfalls": []}
    results, _, _ = enforce({"credit": leaked}, {}, snapshot(80000), profile(80000), {})
    credit = results["credit"]
    assert credit["recommendations"] == []
    assert credit["reward_estimates"]["net_savings"] is None
    assert credit["reward_estimates"]["annual_reward_earned"] is None
    assert credit["publication"]["status"] == "withheld"
    blob = json.dumps(results)
    for name in NAMED_CARDS:
        assert name not in blob
