"""Six small issues from the local end-to-end run with made-up accounts (14 Dec 2026).

Each test fails on the code before the fix. Expected figures are worked out by hand in the comments.
"""
import ast
import json
import re
import uuid
from datetime import date, datetime as real_datetime, timezone
from pathlib import Path

import pytest

import backend.services.chat_service as cs
from backend.services import output_guard
from engines import goal_tracking as gt
from engines.advice import ContributionEligibility, incompatible_instruction
from tests.planning.test_goal_tracking import _pilot, account, add_goal, goal, two_years_out
from tests.test_stage_c_statements import synthetic_config  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
RS = 100
AS_OF = date(2026, 12, 13)


# ── 1. No named funds, AMCs or products in advice text ────────────────────

def _optimizer_fallback(savings, expenses):
    from agents.optimizer_agent import _fallback_response
    profile = {"monthly_income": 85_000, "monthly_expenses": expenses, "existing_savings": savings,
               "existing_investments": 0, "employment_type": "salaried"}
    return _fallback_response(profile, 0, 0, 0, 0, 0, {}, {})


def test_optimizer_fallback_keeps_building_a_short_emergency_fund_and_names_no_fund():
    # Savings ₹1,00,000; six months of ₹40,000 expenses is ₹2,40,000: ₹1,40,000 short.
    out = _optimizer_fallback(100_000, 40_000)
    text = json.dumps(out, ensure_ascii=False)
    assert "Parag Parikh" not in text and "liquid" not in text.lower()
    op = next(o for o in out["optimization_opportunities"] if "Emergency" in o["area"])
    assert op["area"] == "Finish Building Your Emergency Fund"
    assert op["current_state"] == "Rs 1,00,000 saved; six months of expenses is Rs 2,40,000"
    assert op["optimized_state"] == "Rs 1,40,000 more, kept in an easy-access savings account"
    assert op["annual_benefit_rupees"] == 0
    # Nothing in it reads as an instruction to invest, even with nothing safe to invest.
    for step in op["steps"]:
        assert not incompatible_instruction(step, ContributionEligibility(0, "nothing to invest"))


def test_optimizer_fallback_with_a_full_emergency_fund_uses_a_generic_fund_category():
    # Savings ₹3,00,000 against ₹2,40,000 needed. Move ₹3,00,000 − ₹40,000 = ₹2,60,000; 3% of ₹3,00,000 = ₹9,000.
    out = _optimizer_fallback(300_000, 40_000)
    op = next(o for o in out["optimization_opportunities"] if "Emergency" in o["area"])
    assert op["area"] == "Move Emergency Fund to a Liquid or Overnight Fund"
    assert "Move Rs 2,60,000 to a liquid or overnight fund (direct plan)" in op["steps"]
    assert op["annual_benefit_rupees"] == 9_000
    assert not output_guard._NAMED.search(json.dumps(out))


_FUND_BRANDS = re.compile(
    r"\b(?:mirae|uti|parag parikh|ppfas|nippon|motilal|icici prudential|aditya birla|canara robeco|franklin|"
    r"dsp|edelweiss|bandhan|invesco|sundaram|quant mutual)\b"
    r"|\b(?:hdfc|sbi|axis|kotak|tata|icici)\b[^\n]{0,40}\b(?:fund|equity|saver|tax saver)\b", re.I)


def test_no_fund_or_amc_names_in_advice_text():
    """Every string literal in agents/, engines/, backend/ and intelligence/ (the guard's own pattern aside)."""
    found = []
    for folder in ("agents", "engines", "backend", "intelligence"):
        for path in (ROOT / folder).rglob("*.py"):
            if path.name == "output_guard.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and _FUND_BRANDS.search(node.value):
                    found.append(f"{path.relative_to(ROOT)}: {node.value[:60]}")
    assert found == []


def test_investment_engine_plan_names_categories_not_funds():
    from engines.investment_engine import InvestmentEngine
    profile = {"age": 30, "monthly_income": 200_000, "monthly_expenses": 40_000, "existing_savings": 240_000,
               "existing_investments": 0, "existing_debts": 0, "risk_tolerance": "high",
               "investment_horizon": "long", "employment_type": "salaried", "financial_goals": ["retirement"],
               "available_monthly_contribution": 100_000}
    engine = InvestmentEngine()
    plan = engine.build_sip_plan(profile, engine.get_allocation(profile))["sip_plan"]
    names = [p["instrument"] for p in plan]
    assert "ELSS Fund (Direct plan)" in names and "Nifty 50 Index Fund (Direct plan)" in names
    assert "Liquid Fund (Direct plan)" in names
    assert not any(output_guard._NAMED.search(n) for n in names)


# ── 2. Summary and Health do not say "on track" while a goal has a gap ─────

def _tracking():
    # Account a: safe to invest ₹22,950. Car: ₹5,40,000 over 24 months = ₹22,500, fits; ₹450 left.
    # Retirement: ₹30,00,000 over 240 months = ₹12,500; ₹12,500 − ₹450 = ₹12,050 a month gap.
    goals = [goal("Car", 540_000, 0, "2028-12-13"), goal("Retirement", 3_000_000, 0, "2046-12-13", priority=2)]
    return gt.track(goals, AS_OF, 22_950 * RS)


def _results():
    return {"health": {"overall_score": 72, "priority_actions": [
                "Continue financial discipline — you are on the right track",
                "Keep your income and spending entries up to date so the figures stay current"],
                       "strengths": ["You are tracking your finances — that is the first step"]},
            "summary": {"executive_summary": "Your financial health score is 72/100 (B). You are on the right "
                                             "track with your goals. Keep going.",
                        "personalized_message": "Good work, you're on track.",
                        "top_priorities": [{"priority": 1, "action": "Stay on track with your car goal"},
                                           {"priority": 2, "action": "Review subscriptions"}]}}


SENTENCE = ("Goal check: 1 of your 2 saved goals needs ₹12,050 more a month than your safe-to-invest amount "
            "leaves for it.")


def test_goal_gap_replaces_on_track_wording_in_summary_and_health():
    tracking = _tracking()
    assert [g["status"] for g in tracking["goals"]] == [gt.ON_TRACK, gt.NEEDS_MORE]
    out = output_guard.apply_goal_tracking(_results(), tracking)
    health, summary = out["health"], out["summary"]
    assert health["priority_actions"] == [
        "Keep your income and spending entries up to date so the figures stay current", SENTENCE]
    assert health["strengths"] == ["You are tracking your finances — that is the first step"]
    assert summary["executive_summary"] == f"Your financial health score is 72/100 (B). Keep going. {SENTENCE}"
    assert summary["personalized_message"] == ""
    assert summary["top_priorities"] == [{"priority": 1, "action": "Review subscriptions"}]
    blob = json.dumps(out, ensure_ascii=False).lower()
    assert "right track" not in blob and "on track" not in blob
    assert not re.search(r"₹[0-9,]+\.\d", SENTENCE) and not output_guard.unchecked_claim(SENTENCE)
    # Applying again (a saved run read later) keeps one goal-check sentence.
    again = output_guard.apply_goal_tracking(out, tracking)
    assert again["summary"]["executive_summary"].count("Goal check:") == 1
    assert again["health"]["priority_actions"].count(SENTENCE) == 1


def test_goal_sentence_counts_passed_dates_and_several_goals():
    goals = [goal("Car", 540_000, 0, "2028-12-13"), goal("House", 1_200_000, 0, "2028-12-13", priority=2),
             goal("Trip", 70_000, 0, "2026-01-01", priority=3), goal("Bike", 240_000, 0, "2027-12-13", priority=4)]
    # Room ₹22,950: Car ₹22,500 fits, ₹450 left. House ₹50,000 − ₹450 = ₹49,550 gap. Bike ₹20,000, nothing left:
    # ₹20,000 gap. ₹49,550 + ₹20,000 = ₹69,550. Trip's date has passed.
    text = output_guard.goal_gap_sentence(gt.track(goals, AS_OF, 22_950 * RS))
    assert text == ("Goal check: 2 of your 4 saved goals need ₹69,550 more a month in total than your "
                    "safe-to-invest amount leaves for them, and 1 is past its target date.")
    only_passed = gt.track([goal("Laptop", 70_000, 0, "2026-06-01")], AS_OF, 0)
    assert output_guard.goal_gap_sentence(only_passed) == (
        "Goal check: your saved goal is past its target date with money still to set aside.")


def test_goal_tracking_off_or_no_gap_leaves_the_wording_unchanged():
    results = _results()
    assert output_guard.apply_goal_tracking(results, None) is results
    fits = gt.track([goal("Car", 540_000, 0, "2028-12-13")], AS_OF, 22_950 * RS)
    out = output_guard.apply_goal_tracking(_results(), fits)
    assert out == _results()


def test_saved_analysis_health_and_summary_follow_the_goal_check(client, monkeypatch, synthetic_config):
    headers = account(client)        # ₹1,00,000 in, ₹40,000 out, emergency fund full: ₹54,000 safe to invest
    _pilot(monkeypatch)
    when = two_years_out()
    add_goal(client, headers, "Car", 600_000, 120_000, when)               # ₹4,80,000 / 24 = ₹20,000, fits
    add_goal(client, headers, "House", 1_200_000, 0, when, priority=2)     # ₹50,000; ₹34,000 left: ₹16,000 gap
    run = client.post("/analysis", headers=headers, json={"analysis_type": "full"})
    assert run.status_code == 200, run.text
    expected = ("Goal check: 1 of your 2 saved goals needs ₹16,000 more a month than your safe-to-invest "
                "amount leaves for it.")
    for body in (run.json(), client.get("/analysis/last", headers=headers).json()):
        health, summary = body["results"]["health"], body["results"]["summary"]
        assert not any("track" in a.lower() for a in health["priority_actions"])
        assert expected in health["priority_actions"]
        assert summary["executive_summary"].endswith(expected)
        assert "right track" not in json.dumps(body["results"]).lower()
    # Switched off: the saved run is shown as it was stored; the view adds or removes nothing.
    _pilot(monkeypatch, on=False)
    last = client.get("/analysis/last", headers=headers).json()["results"]
    assert last["summary"]["executive_summary"].count("Goal check:") == 1


def test_without_goal_tracking_the_run_is_unchanged(client, monkeypatch, synthetic_config):
    headers = account(client)
    run = client.post("/analysis", headers=headers, json={"analysis_type": "full"}).json()
    assert "Goal check:" not in json.dumps(run["results"], ensure_ascii=False)


# ── 3. Chat: a goal name that is not saved ────────────────────────────────

def test_chat_says_first_that_no_goal_by_that_name_is_saved():
    reply = cs.goal_tracking_reply("Asha", _tracking(), "Am I on track for my house goal?")
    assert reply.startswith("You have no saved goal called “house” in Plan, Asha. "
                            "Here is how the goals you have saved stand")
    assert "“Car”: on track." in reply and "“Retirement”: needs more each month." in reply
    assert not output_guard.unchecked_claim(reply)
    # A saved goal, or no goal named at all, reads as before.
    for question in ("Am I on track for my car goal?", "How are my goals doing?", "Am I on track for my goals?",
                     "How is my savings goal doing?"):
        assert "no saved goal called" not in cs.goal_tracking_reply("Asha", _tracking(), question)


@pytest.mark.parametrize("question,name", [
    ("Am I on track for my house goal?", "house"), ("Am I on track for my new house goal?", "new house"),
    ("am i on track for my wedding?", "wedding"), ("Am I on track for the car goal by 2028?", "car"),
    ("How are my goals doing?", None), ("Am I on track for my goals?", None),
    ("How is my savings goal?", None), ("Am I on track for my next goal?", None),
])
def test_asked_goal_name(question, name):
    assert cs._asked_goal_name(question) == name


def test_chat_api_house_goal_when_only_other_goals_are_saved(client, monkeypatch, synthetic_config):
    headers = account(client)
    _pilot(monkeypatch)
    add_goal(client, headers, "Car", 600_000, 120_000, two_years_out())

    def model(**kw):
        pytest.fail("Goal status must come from fixed rules, not the model")
    monkeypatch.setattr(cs, "call_llm", model)
    monkeypatch.setattr(cs, "stream_llm", model)
    out = client.post("/chat", headers=headers, json={"message": "Am I on track for my house goal?",
                                                      "client_message_id": uuid.uuid4().hex}).json()
    assert out["reply_source"] == "rules_goal_tracking"
    assert out["reply"].startswith("You have no saved goal called “house” in Plan")
    assert "“Car”: on track." in out["reply"]


# ── 5. India's date, not the server's UTC date ────────────────────────────

# 01:00 IST on 14 Dec 2026 is 19:30 UTC on 13 Dec 2026.
UTC_NOW = real_datetime(2026, 12, 13, 19, 30, tzinfo=timezone.utc)


@pytest.fixture
def early_morning_in_india(monkeypatch):
    import importlib
    import backend.finance.importers.mapped as mapped
    import backend.finance.importers.synthetic as synthetic
    import backend.integrations.service as integrations
    import backend.schemas.household as household
    import backend.schemas.statements as statements

    class ServerDate(date):
        @classmethod
        def today(cls):
            return UTC_NOW.date()

    class ServerClock(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return UTC_NOW.astimezone(tz) if tz else UTC_NOW.replace(tzinfo=None)

    try:
        monkeypatch.setattr(importlib.import_module("backend.core.india_date"), "datetime", ServerClock)
    except ModuleNotFoundError:   # code from before India's date was used: the checks read the server date
        pass
    for module in (mapped, synthetic, integrations, household, statements):
        monkeypatch.setattr(module, "date", ServerDate)   # the server's own clock says 13 Dec


def test_household_valuation_dated_indias_today_is_accepted(early_morning_in_india):
    from pydantic import ValidationError
    from backend.schemas.household import Observation
    row = dict(reference="home", kind="asset", value_paise=100, share_bps=10000)
    assert Observation(**row, valued_on=date(2026, 12, 14)).valued_on == date(2026, 12, 14)
    with pytest.raises(ValidationError):
        Observation(**row, valued_on=date(2026, 12, 15))


def test_manual_cash_posted_indias_today_is_accepted(early_morning_in_india):
    from pydantic import ValidationError
    from backend.schemas.statements import ManualCash
    entry = dict(expected_revision=0, idempotency_key="cash-entry-1", reason="Synthetic", account_id="a",
                 amount_paise=-12345, description="Synthetic", category="purchase")
    assert ManualCash(**entry, posting_date=date(2026, 12, 14)).posting_date == date(2026, 12, 14)
    with pytest.raises(ValidationError):
        ManualCash(**entry, posting_date=date(2026, 12, 15))


def test_mapped_import_row_dated_indias_today_is_not_in_the_future(early_morning_in_india):
    from backend.finance.importers.mapped import Mapping, preview
    mapping = Mapping(date_column=0, date_format="%Y-%m-%d", description_column=1, amount_mode="signed",
                      amount_column=2)
    content = b"date,description,amount\n2026-12-14,Tea,-120.00\n2026-12-15,Lunch,-250.00\n"
    result = preview(content, mapping, max_rows=10, max_bytes=10_000)
    assert [r["posting_date"] for r in result["all_rows"]] == ["2026-12-14"]
    assert [(e["line"], e["code"]) for e in result["errors"]] == [(3, "future_date")]
    assert result["errors"][0]["message"]


def test_synthetic_statement_ending_indias_today_is_accepted(early_morning_in_india):
    from backend.finance.importers.synthetic import ParseError, parse
    head = "SYNTHETIC-INR-v1,ACC_1,2026-12-01,{end},,\ndate,description,reference,signed_rupees,category\n"
    rows = "2026-12-14,Tea,r1,-120.00,purchase\n"
    parse(head.format(end="2026-12-14").encode() + rows.encode(), max_rows=10, max_bytes=10_000)
    with pytest.raises(ParseError, match="invalid_period"):
        parse(head.format(end="2026-12-15").encode() + rows.encode(), max_rows=10, max_bytes=10_000)


def test_provider_record_dated_indias_today_is_accepted(early_morning_in_india):
    from fastapi import HTTPException
    from backend.integrations.service import _clean
    row = {"posting_date": "2026-12-14", "amount_paise": -100, "event_id": "e1", "description": "Tea"}
    assert _clean(row)["posting_date"] == "2026-12-14"
    with pytest.raises(HTTPException):
        _clean({**row, "posting_date": "2026-12-15"})


def test_no_user_facing_future_check_uses_the_server_date():
    for folder in ("backend/schemas", "backend/finance", "backend/integrations", "backend/services",
                   "backend/controllers"):
        for path in (ROOT / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            assert not re.search(r">\s*date\.today\(\)|>\s*datetime\.utcnow\(\)\.date\(\)", text), path


# ── 6. Why safe to invest is unknown after an imported month ──────────────

def test_ledger_reason_says_why_the_amount_is_unknown():
    from backend.services.finance_snapshot_service import ledger_contribution_reason
    text = ledger_contribution_reason("November 2026", 0)
    assert "Your profile figures drive the plan" not in text
    assert text == ("Income and spending for November 2026 come from your imported bank entries, and they replace "
                    "the income and expenses in your profile. Advisor does not work out a monthly investment amount "
                    "from bank entries, because the money left over in one month does not show what you can set "
                    "aside every month. So that amount, and the goal checks that use it, show as unknown while "
                    "your figures come from imported bank entries. Your profile's savings, debts and EMIs still "
                    "count.")
    short = ledger_contribution_reason("November 2026", 500_000)
    assert short.endswith("Spending was more than income that month, so there is nothing to invest.")
    for reason in (text, short):
        for eligible in (ContributionEligibility(None, "x"), ContributionEligibility(0, "x")):
            assert not incompatible_instruction(reason, eligible)
        assert not output_guard.unchecked_claim(reason)
