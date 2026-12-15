"""Flaws seen on the live pilot on 15 Dec 2026, reproduced with made-up figures shaped like a real account:
typed income above bank-derived income, a small emergency fund, typed investments plus saved holdings.
"""
from types import SimpleNamespace

from agents.health_agent import _emergency_topup_text, _generate_detailed_warnings
from backend.services import finance_snapshot_service as fss
from backend.services.output_guard import emergency_fund_line, emergency_text_matches, enforce
from engines.cashflow import build_snapshot
from engines.financial_health_engine import FinancialHealthEngine


def _snap():
    # ₹85,000 income, ₹52,000 expenses, ₹40,000 saved, ₹7,000 EMI: gap ₹2,72,000, top-up ₹22,667.
    return build_snapshot(dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
                               investments_paise=15000000, debt_balance_paise=0,
                               monthly_debt_payment_paise=800000, credit_score=750))


def _profile():
    return dict(age=23, employment_type="salaried", risk_tolerance="moderate", investment_horizon="long",
                monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
                existing_savings=40000, existing_investments=150000, existing_debts=0, credit_score=750,
                financial_goals=["car"], available_monthly_contribution=2099)


def test_ai_emergency_amount_and_months_replaced_by_rule_figures():
    snap = _snap()
    assert snap.reserve_funding_paise == 2266667
    wrong = "Allocate ₹20,000 of the monthly surplus to the emergency fund. Reach the 6-month fund in 14 months."
    assert not emergency_text_matches(wrong, snap)
    health = {"priority_actions": [wrong, "Review your subscriptions every quarter."],
              "improvement_areas": [{"area": "Emergency fund", "current": "₹40,000", "target": "₹3,12,000",
                                     "action_steps": ["Save ₹20,000 a month for 14 months toward emergencies."]}]}
    results, _, _ = enforce({"health": health}, {}, snap, _profile(), {"overall_score": 61, "grade": "B"})
    out = results["health"]
    line = emergency_fund_line(snap)
    assert "22,667" in line and "about 12 months" in line and "2,72,000" in line
    assert out["priority_actions"][0] == line
    assert "Review your subscriptions every quarter." in out["priority_actions"]
    blob = str(out)
    assert "20,000" not in blob and "14 months" not in blob
    # Lines that already use the rule figures are kept as written.
    assert emergency_text_matches("Add ₹22,667 a month to the emergency fund for about 12 months.", snap)
    assert emergency_text_matches("Aim for 6 months of expenses (₹3,12,000) in your emergency fund.", snap)


def test_health_prompt_gives_the_same_top_up_as_the_rules():
    metrics = FinancialHealthEngine().calculate(_profile())["raw_metrics"]
    assert "22,667" in _emergency_topup_text(metrics) and "about 12 months" in _emergency_topup_text(metrics)


def test_small_emergency_fund_is_not_called_no_emergency_fund():
    profile = _profile()
    engine = FinancialHealthEngine().calculate(profile)
    titles = [w["title"] for w in _generate_detailed_warnings(profile, engine)]
    assert "Emergency Fund Under 1 Month" in titles and "No Emergency Fund" not in titles
    warn = next(w for w in _generate_detailed_warnings(profile, engine) if w["title"] == "Emergency Fund Under 1 Month")
    assert warn["severity"] == "critical" and "40,000" in warn["summary"] and "0.8 months" in warn["summary"]

    profile["existing_savings"] = 0
    engine = FinancialHealthEngine().calculate(profile)
    assert "No Emergency Fund" in [w["title"] for w in _generate_detailed_warnings(profile, engine)]


def test_unused_imported_month_says_the_declared_figure_is_used():
    profile = SimpleNamespace(monthly_income_paise=8500000, monthly_expenses_paise=5200000, revision=3)
    facts = {"income_paise": 6000000, "spending_paise": 4216456}
    report = SimpleNamespace(month="2026-11", id="r1")
    rows = {r["metric"]: r for r in fss._ledger_conflicts(profile, facts, report, used="profile")}
    assert rows["expenses_paise"]["used_source"] == "user_declared"
    assert rows["expenses_paise"]["used_paise"] == 5200000
    assert rows["expenses_paise"]["conflict"] is True
    # When the month does replace the profile, the note keeps naming the account entries.
    rows = {r["metric"]: r for r in fss._ledger_conflicts(profile, facts, report)}
    assert rows["expenses_paise"]["used_source"] == "ledger"


class _FakeDb:
    def __init__(self, latest_id):
        self.latest_id = latest_id

    def query(self, *_):
        return self

    def filter_by(self, **_):
        return self

    def order_by(self, *_):
        return self

    def first(self):
        return (self.latest_id,) if self.latest_id else None


def test_report_already_out_of_date_does_not_mark_fresh_analysis_out_of_date(monkeypatch):
    from backend.services import planning_service
    state = {"accounts": {"a1": [4, 1]}, "planning": {"g1": 2}, "stale": True}
    monkeypatch.setattr(fss.reports, "vector", lambda db, owner: state["accounts"])
    monkeypatch.setattr(fss.reports, "read", lambda db, owner, rid: {"stale": state["stale"]})
    monkeypatch.setattr(planning_service, "vector", lambda db, owner: state["planning"])
    snapshot = {"source_revision_vector": {"ledger_report_id": "r1", "seen": {
        "report_stale": True, "accounts": {"a1": [4, 1]}, "planning": {"g1": 2}}}}
    db = _FakeDb("r1")
    assert fss.sources_changed(db, "u1", snapshot) is False          # nothing changed since the run
    state["planning"] = {"g1": 3}
    assert fss.sources_changed(db, "u1", snapshot) is True           # a goal changed after the run
    state["planning"] = {"g1": 2}
    state["accounts"] = {"a1": [5, 1]}
    assert fss.sources_changed(db, "u1", snapshot) is True           # new bank entries after the run
    state["accounts"] = {"a1": [4, 1]}
    assert fss.sources_changed(_FakeDb("r2"), "u1", snapshot) is True  # a newer monthly report
    # Snapshots saved before this change keep the old rule.
    assert fss.sources_changed(db, "u1", {"source_revision_vector": {"ledger_report_id": "r1"}}) is True
