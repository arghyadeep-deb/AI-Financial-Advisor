"""Plain-language answers added after the December pilot test run (synthetic figures only)."""
from dataclasses import replace

from backend.services.chat_service import deterministic_reply, score_explanation, topic_facts
from backend.services.finance_snapshot_service import month_label, source_note, missing_label
from engines.cashflow import build_snapshot
from engines.financial_health_engine import FinancialHealthEngine

R = 100


def snap(**kw):
    base = dict(income_paise=85_000 * R, expenses_paise=52_000 * R, savings_paise=40_000 * R,
                investments_paise=150_000 * R, debt_balance_paise=600_000 * R,
                monthly_debt_payment_paise=8_000 * R, credit_score=742)
    base.update(kw)
    return build_snapshot(base, owner_id=1, profile_revision=1)


def test_health_score_uses_emi_ratio_not_total_loan():
    profile = dict(monthly_income=85000, monthly_expenses=52000, existing_savings=40000,
                   existing_investments=150000, existing_debts=600000, monthly_debt_payment=8000,
                   credit_score=742, age=29)
    result = FinancialHealthEngine().calculate(profile)
    m, c = result["raw_metrics"], result["component_scores"]
    assert round(m["dti_ratio"], 1) == 9.4          # 8,000 / 85,000
    assert round(m["savings_rate"], 1) == 29.4      # (85,000 - 52,000 - 8,000) / 85,000
    assert c == {"savings_rate": 20, "emergency_fund": 0, "debt_ratio": 25, "investment_rate": 8, "credit_score": 6}
    assert result["overall_score"] == 59


def test_emergency_question_gets_the_target_gap_and_monthly_amount():
    facts, step = topic_facts(snap(), "How much should I keep as an emergency fund?")
    assert "Rs 3,12,000" in facts and "Rs 2,72,000" in facts and "Rs 22,666.67" in facts
    assert "Rs 3,60,000" in facts  # with EMIs covered too


def test_emergency_answer_waits_for_a_deficit_to_close():
    facts, _ = topic_facts(snap(expenses_paise=95_000 * R), "emergency fund?")
    assert "gap is closed" in facts and "a month closes it" not in facts


def test_emi_question_uses_share_of_income():
    facts, _ = topic_facts(snap(), "Are my loan EMIs too high?")
    assert "9.4%" in facts and "light" in facts and "Rs 6,00,000" in facts


def test_score_question_explains_each_part():
    profile = dict(monthly_income=85000, monthly_expenses=52000, existing_savings=40000,
                   existing_investments=150000, existing_debts=600000, monthly_debt_payment=8000,
                   credit_score=742, age=29)
    health = FinancialHealthEngine().calculate(profile)
    text = score_explanation(health)
    assert "59/100" in text and "Emergency fund: 0.8 months (0/25)" in text
    assert "most points are lost on emergency fund" in text
    reply = deterministic_reply("Fictional", snap(), "why is my score low?", reason="consent_off", health=health)
    assert "59/100" in reply


def test_source_note_is_plain():
    s = snap()
    assert source_note(s) == "Figures come from your saved profile, not from bank records."
    pending = replace(s, coverage="profile_aggregates;ledger_month_unverified",
                      source_revision_vector={"ledger_month": "2026-11"})
    assert "November 2026" in source_note(pending) and "need a category" in source_note(pending)
    observed = replace(s, coverage="observed_ledger;household_inventory_unconfirmed;partial_or_unverified",
                       as_of="2026-10")
    assert "October 2026" in source_note(observed) and "rough" in source_note(observed)
    assert month_label("2026-01") == "January 2026"
    assert missing_label("forward_flow") == "expected income and bills for the coming months"
