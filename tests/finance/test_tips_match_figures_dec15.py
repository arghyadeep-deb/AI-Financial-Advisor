"""Every tip must use the app's own figures (15 Dec 2026 live check: Health told the user to move
₹5,000 a month from Wants to investments while the safe amount to invest was ₹2,099)."""
from backend.services.output_guard import (_wrong_invest_amount, clean_tip_text, enforce, invest_line)
from engines.cashflow import build_snapshot
from engines.financial_health_engine import FinancialHealthEngine
from agents.health_agent import _fallback_response, _safe_to_invest_text


def _snap():
    return build_snapshot(dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
                               investments_paise=15000000, debt_balance_paise=0,
                               monthly_debt_payment_paise=800000, credit_score=750))


def _profile(**kw):
    p = dict(age=23, employment_type="salaried", risk_tolerance="moderate", investment_horizon="long",
             monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
             existing_savings=40000, existing_investments=150000, existing_debts=0, credit_score=750,
             financial_goals=["car"])
    p.update(kw)
    return p


def _safe(snap):
    return snap.available_contribution_paise // 100


def _engine(snap):
    return FinancialHealthEngine().calculate(_profile(available_monthly_contribution=_safe(snap)))


def test_wants_to_investments_tip_replaced_by_safe_amount():
    snap = _snap()
    safe = _safe(snap)
    assert 0 < safe < 5000
    bad = "Redirect ₹5,000 from the 'Wants' category each month to investments."
    assert _wrong_invest_amount(bad, snap) == [5000]
    health = {"priority_actions": [bad, "Review your subscriptions every quarter."],
              "improvement_areas": [{"area": "Investments", "current": "14.7% of a year's income",
                                     "target": "20%+ of a year's income", "action_steps": [bad]}],
              "monthly_budget_suggestion": {"needs": 1, "wants": 2, "savings_investments": 3, "note": "x"}}
    results, _, _ = enforce({"health": health}, {}, snap, _profile(available_monthly_contribution=safe), _engine(snap))
    out = results["health"]
    blob = str(out)
    assert "5,000" not in blob
    line = invest_line(snap)
    assert f"{safe:,}" in line
    assert line in out["priority_actions"] and "Review your subscriptions every quarter." in out["priority_actions"]
    assert out["improvement_areas"][0]["action_steps"] == [line]
    b = out["monthly_budget_suggestion"]
    assert (b["needs"], b["wants"], b["savings_investments"]) == (42500, 17000, 25500)
    assert "22,667" in b["note"] and f"{safe:,}" in b["note"]


def test_emergency_top_up_is_not_read_as_an_investing_amount():
    snap = _snap()
    for ok in ("Allocate ₹22,667 a month to your emergency fund.",
               "Put ₹22,667 a month toward the emergency fund, then put the rest to investments.",
               f"Invest ₹{_safe(snap):,} a month in an index fund."):
        assert _wrong_invest_amount(ok, snap) == [], ok
    for bad in ("Move ₹10,000 a month from wants into equity mutual funds.",
                "Invest ₹13,000 every month.", "Put ₹8,000 into a SIP."):
        assert _wrong_invest_amount(bad, snap), bad


def test_untraced_amount_sentence_dropped_but_rest_kept():
    snap = _snap()
    allowed = {42500, 17000, 25500, 22667, 272000}
    text, changed, investing = clean_tip_text(
        "Keep wants within ₹17,000 a month. Cut ₹3,333 from dining out.", snap, allowed)
    assert changed and not investing and text == "Keep wants within ₹17,000 a month."


def test_rule_written_fallback_keeps_its_own_amounts():
    snap = _snap()
    prof = _profile(available_monthly_contribution=_safe(snap))
    engine = FinancialHealthEngine()
    fb = _fallback_response(prof, engine.calculate(prof), engine.get_improvement_suggestions(prof),
                            engine.calculate(prof)["budget_suggestion"])
    fb["fallback_used"] = True
    before = list(fb["priority_actions"])
    results, _, _ = enforce({"health": fb}, {}, snap, prof, engine.calculate(prof))
    assert results["health"]["priority_actions"] == before
    inv = next(a for a in results["health"]["improvement_areas"] if a["area"] == "Investments")
    assert inv["action_steps"][0].startswith(f"Invest Rs {_safe(snap):,} a month")


def test_health_prompt_gives_the_safe_amount():
    assert _safe_to_invest_text({"available_monthly_contribution": 2099.99}) == "Rs 2,099/month"
    assert "do not suggest investing" in _safe_to_invest_text({"available_monthly_contribution": 0})
    assert "not worked out" in _safe_to_invest_text({})


def test_chat_drops_wrong_investing_sentence_but_keeps_comparisons_and_lists():
    from backend.services.output_guard import align_invest_sentences
    snap = _snap()
    safe = _safe(snap)
    reply = ("Your safe amount is ₹2,099 a month.\n- Put ₹5,000 into a SIP every month.\n"
             f"- Investing ₹5,000 is more than the ₹{safe:,} that is safe.\nKeep going!")
    out = align_invest_sentences(reply, snap)
    assert "Put ₹5,000 into a SIP" not in out
    assert f"- Investing ₹5,000 is more than the ₹{safe:,} that is safe." in out
    assert out.endswith(invest_line(snap)) and "\nKeep going!" in out
    plain = "Your safe amount is ₹2,099 a month. Keep going!"
    assert align_invest_sentences(plain, snap) == plain


def test_investment_key_advice_and_rationale_use_plan_figures():
    snap = _snap()
    safe = _safe(snap)
    inv = {"monthly_sip_plan": [{"instrument": "Index fund", "category": "equity", "monthly_amount": safe,
                                 "rationale": "Core holding. Put ₹13,000 into it once your bonus arrives."}],
           "total_monthly_investment": safe,
           "key_advice": "Invest ₹13,000 a month for 10 years. Review once a year."}
    results, _, _ = enforce({"investment": inv}, {}, snap, _profile(available_monthly_contribution=safe), None)
    out = results["investment"]
    assert "13,000" not in str(out)
    assert "13,000" not in str(out.get("key_advice"))
    from backend.services.output_guard import _guard_investment
    raw = _guard_investment({**inv, "monthly_sip_plan": [dict(inv["monthly_sip_plan"][0])]}, snap,
                            _profile(available_monthly_contribution=safe, risk_tolerance="aggressive"))
    assert "13,000" not in str(raw)


def test_optimizer_untraced_benefit_hidden_and_text_trimmed():
    snap = _snap()
    opt = {"optimization_opportunities": [
        {"area": "Wants spending", "current_state": "Wants above ₹17,000", "optimized_state": "Wants at ₹17,000",
         "annual_benefit_rupees": 61234, "steps": ["Cut dining out by ₹4,321 a month.", "Review subscriptions."]}]}
    results, _, _ = enforce({"optimizer": opt}, {}, snap, _profile(available_monthly_contribution=_safe(snap)),
                            _engine(snap))
    op = results["optimizer"]["optimization_opportunities"][0]
    assert op["annual_benefit_rupees"] is None
    assert op["steps"] == ["Review subscriptions."]
    assert op["optimized_state"] == "Wants at ₹17,000"
