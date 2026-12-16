"""QA: a monthly report must count EMIs as cash out. Rs60,000 in, Rs35,000 spent, Rs5,000 EMI -> Rs20,000 left."""
from types import SimpleNamespace
from uuid import uuid4

from agents.monthly_finance_explanation import explain
from backend.finance.ledger import metrics
from backend.services.monthly_report_service import cash_remaining, debt_payments

R = 100  # paise per rupee


def entry(amount_rupees, *components):
    return SimpleNamespace(id=str(uuid4()), active=True, amount_paise=amount_rupees * R,
                           components=[{'category': c, 'amount_paise': v * R} for c, v in components])


def qa_month():
    return [entry(60_000, ('income', 60_000)),
            entry(-20_000, ('purchase', -20_000)),
            entry(-15_000, ('purchase', -15_000)),
            entry(-5_000, ('unsplit_debt', -5_000))]          # EMI, as suggested for "EMI" descriptions


def test_emi_counts_against_cash_left():
    facts = metrics(qa_month())
    assert facts['income_paise'] == 60_000 * R
    assert facts['spending_paise'] == 35_000 * R
    assert facts['debt_payment_paise'] == 5_000 * R
    assert facts['cash_remaining_paise'] == 20_000 * R
    # All money out is accounted for: spending + debt payments == total debits.
    assert facts['spending_paise'] + facts['debt_payment_paise'] == 40_000 * R
    assert facts['cash_remaining_paise'] == facts['cash_movement_paise']
    # The pre-debt surplus keeps its meaning for the snapshot (EMIs come from the profile there).
    assert facts['recognized_surplus_paise'] == 25_000 * R


def test_split_emi_principal_is_debt_and_interest_is_spending():
    facts = metrics([entry(60_000, ('income', 60_000)), entry(-35_000, ('purchase', -35_000)),
                     entry(-5_000, ('loan_principal', -4_000), ('interest', -1_000))])
    assert facts['spending_paise'] == 36_000 * R
    assert facts['debt_payment_paise'] == 4_000 * R
    assert facts['cash_remaining_paise'] == 20_000 * R


def test_debt_payments_can_turn_cash_left_negative():
    facts = metrics([entry(60_000, ('income', 60_000)), entry(-35_000, ('purchase', -35_000)),
                     entry(-30_000, ('unsplit_debt', -30_000))])
    assert facts['cash_remaining_paise'] == -5_000 * R


def test_older_snapshots_without_the_new_keys_are_derived_the_same_way():
    old = {k: v for k, v in metrics(qa_month()).items() if k not in ('debt_payment_paise', 'cash_remaining_paise')}
    assert debt_payments(old) == 5_000 * R
    assert cash_remaining(old) == 20_000 * R


def test_narrative_lists_debt_payments_and_cash_remaining():
    out = explain({'metrics': metrics(qa_month()), 'selected_scope_complete': True})
    text = out['narrative']
    assert 'Debt payments (EMIs): INR 5000.00.' in text
    assert 'Cash remaining: INR 20000.00.' in text
