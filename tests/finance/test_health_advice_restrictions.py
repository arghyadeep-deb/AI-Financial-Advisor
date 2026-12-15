"""Health publishes no fund, SIP or tax-saving instructions; Portfolio owns those and gates them.

Synthetic data only. Reproduces the review's Health output (named liquid fund, index-fund SIP, tax saving).
"""
import json

from backend.services.output_guard import enforce
from tests.finance.test_fin_advice_contract import profile, snapshot


def test_health_scrubs_named_fund_sip_and_tax_saving_actions():
    health = {
        "priority_actions": [
            "Build emergency fund in an easy-access savings account until the Rs 3,00,000 gap is filled",
            "Start SIP of up to Rs 5,000/month in a diversified index fund",
            "Put Rs 10,000 in the Mirae Asset liquid fund",
            "Use ELSS under 80C to save tax",
        ],
        "detailed_warnings": [{
            "title": "Emergency Fund Below 3 Months",
            "summary": "Only 1.0 months covered.",
            "detail": "This gap may derail SIP continuity during volatility.",
            "action_steps": ["Keep emergency money in a separate, easy-access account.",
                             "Open a liquid fund dedicated to emergencies."],
        }],
    }
    results, _, _ = enforce({"health": health}, {}, snapshot(80000), profile(80000),
                            {"overall_score": 58, "grade": "C"})
    out = results["health"]
    blob = json.dumps(out["priority_actions"] + out["detailed_warnings"][0]["action_steps"])
    for forbidden in ("SIP of", "index fund", "Mirae", "liquid fund", "ELSS", "80C"):
        assert forbidden not in blob
    assert "easy-access savings account" in blob
    assert "separate, easy-access account" in blob
    # Warnings themselves are kept; only restricted action steps are removed.
    assert any(w.get("title") == "Emergency Fund Below 3 Months" for w in out["detailed_warnings"] if isinstance(w, dict))


REVIEW_FIXTURE = {"monthly_income": 80000, "monthly_expenses": 35000, "existing_savings": 120000,
                  "existing_investments": 200000, "existing_debts": 100000, "monthly_debt_payment": 5000,
                  "available_monthly_contribution": 29250, "age": 28, "credit_score": 750,
                  "monthly_credit_spend": 15000, "risk_tolerance": "moderate", "investment_horizon": "long"}


def test_engine_improvement_suggestions_carry_no_named_or_tax_instructions():
    """The deterministic engine, not only the agent, must not emit named products, SIP amounts or tax instructions."""
    from engines.financial_health_engine import FinancialHealthEngine
    from backend.services.output_guard import _health_action_allowed
    suggestions = FinancialHealthEngine().get_improvement_suggestions(REVIEW_FIXTURE)
    steps = [s for item in suggestions for s in item.get("action_steps", [])]
    assert steps
    blocked = [s for s in steps if not _health_action_allowed(s)]
    assert blocked == [], blocked


def test_guard_scrubs_nested_improvement_areas_from_health_payload():
    health = {"improvement_areas": [{"area": "Investment Rate",
                                     "action_steps": ["Start Nifty 50 Index Fund SIP of up to Rs 29,250/month",
                                                      "Open ELSS SIP for 80C tax saving",
                                                      "Investing is below 15% of income"]}]}
    results, _, _ = enforce({"health": health}, {}, snapshot(80000), profile(80000), {"overall_score": 81, "grade": "A"})
    steps = results["health"]["improvement_areas"][0]["action_steps"]
    blob = " ".join(steps)
    assert steps, "a safe step remains"
    for forbidden in ("Nifty", "Index Fund", "SIP", "ELSS", "80C"):
        assert forbidden not in blob
    # Zero capacity: the investing line is replaced by the standard reason, never by a product instruction.
    assert "invest" in blob.lower()


def test_emergency_monthly_step_never_exceeds_what_is_left_after_emis():
    """Local e2e run, 14 Dec 2026: Health said "save Rs 14,000/month" when only Rs 1,000 was left."""
    import agents.health_agent as ha
    from engines.financial_health_engine import FinancialHealthEngine
    engine = FinancialHealthEngine()
    tight = {"monthly_income": 35000, "monthly_expenses": 28000, "existing_savings": 0, "existing_investments": 0,
             "existing_debts": 300000, "monthly_debt_payment": 6000, "age": 24, "credit_score": None}
    nothing_left = {**tight, "monthly_income": 30000, "monthly_expenses": 30000, "existing_debts": 0,
                    "monthly_debt_payment": 0}
    for profile_in, monthly in ((tight, "Rs 1,000/month"), (nothing_left, None)):
        result = engine.calculate(profile_in)
        suggestions = engine.get_improvement_suggestions(profile_in)
        out = ha._fallback_response(profile_in, result, suggestions, result["budget_suggestion"])
        emergency = [a for a in out["priority_actions"] if a.startswith("Build emergency fund")]
        steps = [s for item in suggestions if item["area"] == "Emergency Fund" for s in item["action_steps"]]
        blob = " ".join(emergency + steps)
        assert emergency and steps
        assert "Rs 14,000" not in blob and "Rs 15,000" not in blob
        assert "easy-access savings account" in blob
        if monthly:
            assert monthly in emergency[0] and f"Save {monthly}" in steps[0]
        else:
            assert "/month" not in emergency[0] and "/month" not in steps[0]
