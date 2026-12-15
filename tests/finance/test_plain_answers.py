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
    # Whole rupees, the same Rs 22,667 top-up the Plan and Health pages show (Dec 15: no paise in chat).
    assert "Rs 3,12,000" in facts and "Rs 2,72,000" in facts and "Rs 22,667" in facts
    assert "22,666.67" not in facts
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


# ── local e2e run, 14 Dec 2026 (synthetic accounts) ─────────────────────────
def test_emergency_months_follow_the_real_monthly_top_up():
    # ₹35,000 in, ₹28,000 out, ₹6,000 EMI, nothing saved: gap ₹1,68,000, only ₹1,000 a month is left
    # for the top-up, so the gap takes 168 months, not "about 12".
    s = snap(income_paise=35_000 * R, expenses_paise=28_000 * R, savings_paise=0, investments_paise=0,
             debt_balance_paise=300_000 * R, monthly_debt_payment_paise=6_000 * R)
    assert (s.emergency_gap_paise, s.reserve_funding_paise) == (168_000 * R, 1_000 * R)
    facts, _ = topic_facts(s, "How much emergency fund do I need?")
    assert "Rs 1,000 a month closes it in about 168 months" in facts
    assert "12 months" not in facts


def test_safe_to_invest_prose_never_rounds_up_or_shows_paise():
    from backend.services.output_guard import deterministic_summary
    # ₹60,000 in, ₹35,000 out, ₹2,00,000 saved: gap ₹10,000, top-up ₹833.34, 90% of ₹24,166.66 = ₹21,749.99.
    s = snap(income_paise=60_000 * R, expenses_paise=35_000 * R, savings_paise=200_000 * R,
             investments_paise=0, debt_balance_paise=0, monthly_debt_payment_paise=0)
    assert s.available_contribution_paise == 2_174_999
    reply = deterministic_reply("Fictional", s, "what can I invest?", reason="consent_off")
    summary = deterministic_summary(s, {}, {"overall_score": 70, "grade": "B"})
    for text in (reply, summary["executive_summary"]):
        assert "Rs 21,749 a month" in text and "21,749.99" not in text and "21,750" not in text
    emergency = summary["top_priorities"][0]
    assert emergency["timeline"] == "about 12 months"  # ₹10,000 / ₹833.34 a month


def test_summary_emergency_timeline_uses_the_capped_top_up():
    from backend.services.output_guard import deterministic_summary
    s = snap(income_paise=35_000 * R, expenses_paise=28_000 * R, savings_paise=0, investments_paise=0,
             debt_balance_paise=300_000 * R, monthly_debt_payment_paise=6_000 * R)
    priority = deterministic_summary(s, {}, {"overall_score": 30, "grade": "D"})["top_priorities"][0]
    assert "emergency fund" in priority["action"] and priority["timeline"] == "about 168 months"


def test_summary_asks_for_the_emi_only_when_the_emi_is_missing():
    """Local e2e run, 14 Dec 2026: with figures from a verified imported month (EMI recorded as 0), the summary
    still listed "Add your monthly debt payment so affordability can be calculated"."""
    from backend.services.output_guard import deterministic_summary
    ask = "Add your monthly debt payment so affordability can be calculated"
    profile = snap(income_paise=60_000 * R, expenses_paise=35_000 * R, savings_paise=200_000 * R,
                   investments_paise=0, debt_balance_paise=0, monthly_debt_payment_paise=0)
    ledger = replace(profile, coverage="observed_ledger;household_inventory_unconfirmed;historical_month",
                     available_contribution_paise=None, flow_capacity_paise=None, contribution_status="unavailable",
                     contribution_reason="Income and spending come from your imported bank entries.",
                     missing_inputs=["forward_flow", "eligible_liquid_cash", "household_inventory"])
    actions = [p["action"] for p in deterministic_summary(ledger, {}, {"overall_score": 88, "grade": "A"})["top_priorities"]]
    assert ask not in actions
    no_emi = snap(monthly_debt_payment_paise=None)
    assert no_emi.contribution_status == "unavailable" and "monthly_debt_payment" in no_emi.missing_inputs
    actions = [p["action"] for p in deterministic_summary(no_emi, {}, {"overall_score": 50, "grade": "C"})["top_priorities"]]
    assert ask in actions
