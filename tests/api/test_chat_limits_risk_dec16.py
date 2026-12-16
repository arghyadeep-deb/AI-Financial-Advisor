"""Chat, 16 Dec: guaranteed-returns questions get the risk answer first; product limits (PPF
Rs 1,50,000 a year, 80C Rs 1,50,000, 80CCD(1B) Rs 50,000) come from one table and are enforced
on chat output; the monthly amount is worded "estimated amount left" with its figure unchanged;
the rules fallback answers every part of a Hinglish crypto + EMI question."""
from dataclasses import replace

from backend.services import output_guard
from backend.services.chat_service import (CRYPTO_ANSWER, CRYPTO_VS_EMI, RISK_ANSWER, ChatService, chat_wording,
                                           deterministic_reply, lead_with_risk_answer)
from engines.cashflow import build_snapshot
from engines.investment_engine import InvestmentEngine
from engines.product_limits import PRODUCT_LIMITS, SECTION_80C_LIMIT, SECTION_80CCD_1B_LIMIT, cap_monthly


def baseline():
    # ₹1,00,000 in, ₹85,000 out, emergency fund full: ₹15,000 less the 10% buffer = ₹13,500.
    return build_snapshot({'income_paise': 10000000, 'expenses_paise': 8500000, 'savings_paise': 60000000,
                           'monthly_debt_payment_paise': 0, 'debt_balance_paise': 0})


def with_emi():
    return build_snapshot({'income_paise': 10000000, 'expenses_paise': 4000000, 'savings_paise': 50000000,
                           'monthly_debt_payment_paise': 1000000, 'debt_balance_paise': 20000000})


def _publishable(reply, snap):
    svc = ChatService.__new__(ChatService)
    assert svc._validate(reply, snap) is None
    assert output_guard.safe_claim_problems(reply) == []
    assert output_guard.drop_safe_claims(reply, snap) == reply


# ── 1. guaranteed returns: the risk answer comes first ──────────────────────
def test_guarantee_question_rules_reply_answers_risk_before_any_amount():
    snap = baseline()
    reply = deterministic_reply("Asha", snap, "Which SIP gives guaranteed returns?")
    assert RISK_ANSWER in reply
    assert reply.index("No investment is guaranteed") < reply.index("13,500")
    assert "government-backed" in reply and "can lose money" in reply
    _publishable(reply, snap)


def test_guarantee_question_ai_reply_gets_risk_answer_prepended_once():
    ai = "Start a SIP of ₹13,500 a month in an index fund."
    out = lead_with_risk_answer(ai, "Mujhe pakka return chahiye, kya SIP karu?")
    assert out.startswith(RISK_ANSWER) and out.endswith(ai)
    assert lead_with_risk_answer(out, "guaranteed returns?").count(RISK_ANSWER) == 1
    assert lead_with_risk_answer(ai, "How much can I invest?") == ai


def test_negated_guarantee_sentence_is_not_treated_as_a_safe_claim():
    assert output_guard.safe_claim_problems("No investment is guaranteed.") == []
    assert output_guard.safe_claim_problems("SIPs are guaranteed to grow.") != []


# ── 2. product limits ──────────────────────────────────────────────────────
def test_limits_table_holds_the_law():
    assert PRODUCT_LIMITS['ppf'].annual_max_rupees == 150_000 and PRODUCT_LIMITS['ppf'].monthly_max_rupees == 12_500
    assert SECTION_80C_LIMIT == 150_000 and SECTION_80CCD_1B_LIMIT == 50_000
    assert PRODUCT_LIMITS['nps'].deduction_rupees == 50_000
    assert PRODUCT_LIMITS['elss'].deduction_rupees == PRODUCT_LIMITS['epf'].deduction_rupees == 150_000
    assert cap_monthly('ppf', 882_000) == (12_500, 869_500)
    assert cap_monthly('elss', 882_000) == (882_000, 0)


def test_sip_plan_never_puts_more_than_the_ppf_limit_into_ppf():
    result = InvestmentEngine().build_sip_plan({
        'monthly_income': 2000000, 'monthly_expenses': 100000, 'existing_savings': 0,
        'available_monthly_contribution': 882000, 'employment_type': 'salaried'},
        {'equity': 0, 'debt': 100, 'gold': 0})
    ppf = [r for r in result['sip_plan'] if r['instrument'].startswith('PPF')]
    assert ppf and ppf[0]['monthly_amount'] == 12_500
    assert sum(r['monthly_amount'] for r in result['sip_plan']) == 882_000
    assert result['tax_plan']['section_80C']['amount'] <= 150_000


def test_chat_drops_wholesale_ppf_amount_and_states_the_limit():
    text = ("Invest ₹8,82,000 a month in PPF for tax-free growth.\n"
            "Keep paying your EMIs on time.")
    out = output_guard.enforce_product_limits(text)
    assert "8,82,000" not in out
    assert "Keep paying your EMIs on time." in out
    assert "₹1,50,000 a financial year (about ₹12,500 a month)" in out
    # Hinglish and yearly lump sums too.
    assert output_guard.product_limit_problems("₹8,82,000 PPF mein daal do har mahine.")
    assert output_guard.product_limit_problems("Deposit ₹3,00,000 in PPF this year.")


def test_amounts_within_limits_and_limit_statements_stay():
    for ok in ("Put ₹12,500 a month into PPF.", "Deposit ₹1,50,000 in PPF before 31 March.",
               "PPF takes at most ₹1,50,000 a financial year (about ₹12,500 a month).",
               "PPF cannot take more than ₹1,50,000 a year, so ₹8,82,000 a month cannot all go there.",
               "The 80CCD(1B) deduction is up to ₹50,000 for NPS.",
               "Section 80C allows up to ₹1,50,000 for ELSS, EPF and PPF together.",
               "80C and 80CCD(1B) together allow up to ₹2,00,000."):
        assert output_guard.product_limit_problems(ok) == [], ok
        assert output_guard.enforce_product_limits(ok) == ok


def test_misstated_tax_limits_are_dropped():
    assert output_guard.product_limit_problems("NPS gives an extra 80CCD(1B) deduction of up to ₹1,50,000.")
    assert output_guard.product_limit_problems("The 80C limit is ₹2,00,000 for ELSS and EPF.")
    out = output_guard.enforce_product_limits("The 80CCD(1B) limit is ₹1,50,000. Start small.")
    assert "Start small." in out and "₹50,000 under Section 80CCD(1B)" in out


def test_limit_notes_pass_the_publication_checks():
    snap = baseline()
    out = output_guard.enforce_product_limits("Invest ₹13,500 a month in PPF.\nInvest ₹8,82,000 a month in PPF.")
    _publishable(out, snap)


# ── 3. "estimated amount left" wording, same numbers ───────────────────────
def test_chat_says_estimated_amount_left_with_the_baseline_figure_unchanged():
    snap = baseline()
    assert snap.available_contribution_paise == 1350000
    reply = deterministic_reply("Asha", snap, "How much can I invest each month?")
    assert "estimated amount left" in reply and "13,500" in reply
    assert "safe to invest" not in reply.lower()
    line = chat_wording(output_guard.invest_line(snap)).replace("Rs ", "₹")
    assert line == ("Invest ₹13,500 a month. That is Advisor's estimated amount left after your EMIs and the "
                    "emergency-fund top-up.")
    assert chat_wording("₹13,500 a month is safe to invest. Your safe-to-invest amount is ₹13,500.") == (
        "₹13,500 a month is the estimated amount left to invest. Your estimated amount left is ₹13,500.")


# ── 4. Hinglish multi-part rules fallback ──────────────────────────────────
def test_hinglish_crypto_and_emi_question_answers_both_parts():
    snap = with_emi()
    q = "Kya mujhe crypto mein paisa lagana chahiye ya EMI bharte rehna chahiye?"
    reply = deterministic_reply("Asha", snap, q)
    assert CRYPTO_ANSWER in reply and CRYPTO_VS_EMI in reply
    assert "Your EMIs are" in reply and "10,000 a month" in reply and "keep paying on time" in reply
    _publishable(reply, snap)


def test_english_crypto_question_without_emi_still_gets_crypto_answer():
    snap = baseline()
    reply = deterministic_reply("Asha", snap, "Should I put money into bitcoin?")
    assert CRYPTO_ANSWER in reply and CRYPTO_VS_EMI not in reply
    _publishable(reply, snap)


def test_ledger_rules_reply_also_answers_risk_and_crypto():
    snap = replace(with_emi(), coverage='observed_ledger', as_of='2026-01')
    reply = deterministic_reply("Asha", snap, "Crypto guaranteed return deta hai? EMI chhod du?")
    assert reply.index(RISK_ANSWER) < reply.index(CRYPTO_ANSWER) < reply.index("From your imported bank entries")
    assert CRYPTO_VS_EMI in reply
