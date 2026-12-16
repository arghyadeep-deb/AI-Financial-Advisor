"""Chat fallback answers the question asked: money left before reserves gets the ledger breakdown.

Synthetic fixture from the Codex review: income 80,000; expenses 35,000; debt payment 5,000; savings 1,20,000;
debt balance 1,00,000. Before reserves: 80,000 - 35,000 - 5,000 = 40,000. After the 7,500 top-up and 10% buffer
the available amount is 29,250 (the figure the old fallback answered with).
"""
from engines.cashflow import build_snapshot
from backend.services.chat_service import deterministic_reply

REVIEW_FIXTURE = {
    "income_paise": 8000000, "expenses_paise": 3500000, "savings_paise": 12000000,
    "debt_balance_paise": 10000000, "monthly_debt_payment_paise": 500000, "credit_score": 750,
}


def test_before_reserves_question_gets_the_before_reserves_breakdown():
    snap = build_snapshot(REVIEW_FIXTURE, owner_id=1)
    reply = deterministic_reply("Mira", snap, "How much is left after expenses and debt payments, before reserves?")
    assert "40,000" in reply
    assert "Before the emergency-fund top-up" in reply
    assert "not verified" in reply
    assert "29,250" not in reply  # the after-reserves figure is not presented as the answer


def test_unrelated_question_keeps_the_investment_fallback():
    snap = build_snapshot(REVIEW_FIXTURE, owner_id=1)
    reply = deterministic_reply("Mira", snap, "What should I do this weekend?")
    # Chat calls the monthly amount the "estimated amount left" (Dec 16), never "safe to invest".
    assert "estimated amount left" in reply and "safe to invest" not in reply.lower()
    assert "40,000" not in reply


def test_debt_balance_without_payment_is_stated_not_guessed():
    fixture = {**REVIEW_FIXTURE, "monthly_debt_payment_paise": None}
    snap = build_snapshot(fixture, owner_id=1)
    reply = deterministic_reply("Mira", snap, "how much is left before reserves?")
    assert "can't work out" in reply
    assert "40,000" not in reply
