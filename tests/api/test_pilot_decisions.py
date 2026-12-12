"""Owner decisions for the free pilot (2026-12-12): no split for moderate risk, invite-only sign-up."""
import pytest

from engines.advice import constrain_investment_output
from engines.risk_engine import RiskEngine

PROFILE = {
    "age": 45, "employment_type": "salaried", "monthly_income": 100000, "monthly_expenses": 40000,
    "existing_savings": 600000, "existing_investments": 0, "existing_debts": 0, "monthly_debt_payment": 0,
    "risk_tolerance": "moderate", "investment_horizon": "medium", "financial_goals": ["retirement"],
    "monthly_credit_spend": 0, "top_spend_categories": [],
}
ACCOUNT = {"email": "pilot@example.com", "full_name": "Pilot Person",
           "password": "Quite-long-pass-77", "adult_confirmed": True}


@pytest.mark.parametrize("analysis", ["full", "investment", "summary"])
def test_moderate_risk_gets_no_suggested_split(client, analysis):
    assert RiskEngine().calculate_risk_score(PROFILE)["final_profile"] == "moderate"
    token = client.post("/auth/signup", json=ACCOUNT).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    assert client.post("/profile", json=PROFILE, headers=headers).status_code == 200

    investment = client.post("/analysis", json={"analysis_type": analysis},
                             headers=headers).json()["results"]["investment"]

    assert investment["portfolio_allocation"] == {}
    assert investment["monthly_sip_plan"] == []
    assert investment["stock_recommendations"] == []
    assert investment["lumpsum_suggestions"] == []
    assert investment["allocation_status"]["status"] == "gated"
    assert "moderate" in investment["allocation_status"]["reason"]
    # What the person can afford to set aside is still reported.
    assert investment["total_monthly_investment"] is None
    assert float(investment["contribution"]["available_monthly"]) > 0


@pytest.mark.parametrize("profile", [{"risk_tolerance": "moderate"},
                                     {"risk_tolerance": "high", "chosen_risk_tolerance": "moderate"},
                                     {"risk_tolerance": "moderate", "chosen_risk_tolerance": "high"}])
def test_chosen_or_computed_moderate_both_withhold(profile):
    result = constrain_investment_output(
        {"portfolio_allocation": {"equity": 60, "debt": 30, "gold": 10}},
        {**profile, "available_monthly_contribution": 1000})
    assert result["portfolio_allocation"] == {}


def test_other_levels_keep_the_split():
    result = constrain_investment_output(
        {"portfolio_allocation": {"equity": 76, "debt": 17, "gold": 7}},
        {"risk_tolerance": "high", "available_monthly_contribution": 1000})
    assert result["portfolio_allocation"] == {"equity": 76, "debt": 17, "gold": 7}


def test_invite_only_signup_admits_listed_addresses_only(client, monkeypatch):
    from backend.core.config import config
    monkeypatch.setattr(config, "SIGNUP_INVITE_ONLY", True)
    monkeypatch.setattr(config, "SIGNUP_ALLOWED_EMAILS", frozenset({"pilot@example.com"}))

    refused = client.post("/auth/signup", json={**ACCOUNT, "email": "stranger@example.com"})
    assert refused.status_code == 403
    assert "invite-only" in refused.text

    # Matching ignores case and surrounding space.
    assert client.post("/auth/signup", json={**ACCOUNT, "email": "Pilot@Example.com"}).status_code in (200, 201)


def test_invite_only_with_an_empty_list_admits_nobody(client, monkeypatch):
    from backend.core.config import config
    monkeypatch.setattr(config, "SIGNUP_INVITE_ONLY", True)
    monkeypatch.setattr(config, "SIGNUP_ALLOWED_EMAILS", frozenset())
    assert client.post("/auth/signup", json=ACCOUNT).status_code == 403
