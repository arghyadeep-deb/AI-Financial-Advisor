"""Full live check, 15 Dec 2026 (made-up figures shaped like a real account):
- "Ways to improve" named funds, an FD, a ULIP and a card the user never declared, said to sell them
  and promised 6% on a liquid fund.
- the AI summary's "surplus ₹33,000" was before the ₹8,000 EMI.
- the same step was listed twice (priorities and quick wins).
"""
from backend.services.output_guard import _guard_optimizer, _surplus_after_emi, dedupe_steps, enforce
from engines.cashflow import build_snapshot

LIVE_IDEAS = [
    {"category": "Investments", "current": "Regular plans", "recommendation": "Switch to direct plans", "annual_benefit_rupees": 4000},
    {"category": "Savings", "current": "FD at 4%", "recommendation": "Move ₹40,000 to liquid fund at 6%", "annual_benefit_rupees": 800},
    {"category": "Insurance", "current": "ULIP", "recommendation": "Surrender the ULIP and buy term cover", "annual_benefit_rupees": 0},
    {"category": "Cards", "current": "Standard card", "recommendation": "Get a cashback card", "annual_benefit_rupees": 1500},
    {"category": "Portfolio", "current": "Unbalanced", "recommendation": "Rebalance your portfolio", "annual_benefit_rupees": 0},
    {"category": "Tax", "current": "Not using 80C fully", "recommendation": "Use the rest of your 80C limit through ELSS or PPF", "annual_benefit_rupees": 0},
]


def _snap():
    return build_snapshot(dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
                               investments_paise=15000000, debt_balance_paise=60000000,
                               monthly_debt_payment_paise=800000, credit_score=750))


def _profile():
    return dict(age=23, monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
                existing_savings=40000, existing_investments=150000, existing_debts=600000, credit_score=750,
                risk_tolerance="moderate", investment_horizon="long", employment_type="salaried")


def test_ways_to_improve_keeps_only_what_the_user_declared():
    out = _guard_optimizer({"optimization_opportunities": [dict(x) for x in LIVE_IDEAS]}, _snap(), profile=_profile())
    text = " ".join(str(v) for op in out["optimization_opportunities"] for v in op.values()).lower()
    for banned in ("fd at", "ulip", "cashback", "standard card", "unbalanced", "surrender", "6%", "liquid fund at"):
        assert banned not in text, banned
    assert "direct plan" in text            # kept only as a check, built from the declared ₹1,50,000
    for op in out["optimization_opportunities"]:  # never states he holds regular plans
        assert "regular" not in str(op.get("current_state") or op.get("current") or "").lower()


def test_summary_surplus_says_after_emi_amount():
    text = "You have a monthly surplus of ₹33,000, but your emergency fund is only 0.8 months."
    out = _surplus_after_emi(text, _snap())
    assert out == ("You have a monthly surplus of ₹33,000, but your emergency fund is only 0.8 months. "
                   "That is before your ₹8,000 EMI; after it, about ₹25,000 is left.")
    assert _surplus_after_emi(out, _snap()) == out


def test_quick_wins_do_not_repeat_priorities():
    s = {"top_priorities": [{"action": "Top up your emergency fund by ₹22,667 a month"},
                            {"action": "Invest ₹2,099 a month in a SIP"},
                            {"action": "Start a SIP of ₹2,099 each month"}],
         "quick_wins": [{"action": "Set an auto-transfer to the emergency fund"}, {"action": "Cancel unused subscriptions"}]}
    dedupe_steps(s)
    assert [p["action"] for p in s["top_priorities"]] == ["Top up your emergency fund by ₹22,667 a month", "Invest ₹2,099 a month in a SIP"]
    assert [w["action"] for w in s["quick_wins"]] == ["Cancel unused subscriptions"]
