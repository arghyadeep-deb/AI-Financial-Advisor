"""Every kind of amount in tips and chat must match the app's figures for its topic (15 Dec 2026 live
check: chat said "put about ₹1,200 a month into a liquid saving account" for the emergency fund while
the rules' top-up is ₹22,667; the summary said the investment contribution was unavailable; the Health
emergency card showed "Now —"; two priority actions repeated the same top-up)."""
from backend.services.output_guard import (align_amount_sentences, clean_tip_text, emergency_fund_line,
                                           enforce, invest_line, wrong_role_amounts, drop_wrong_role_sentences)
from engines.cashflow import build_snapshot
from engines.financial_health_engine import FinancialHealthEngine


def _snap(**kw):
    d = dict(income_paise=8500000, expenses_paise=5200000, savings_paise=4000000,
             investments_paise=15000000, debt_balance_paise=0,
             monthly_debt_payment_paise=800000, credit_score=750)
    d.update(kw)
    return build_snapshot(d)


def _profile(snap):
    return dict(age=23, employment_type="salaried", risk_tolerance="moderate", investment_horizon="long",
                monthly_income=85000, monthly_expenses=52000, monthly_debt_payment=8000,
                existing_savings=40000, existing_investments=150000, existing_debts=0, credit_score=750,
                financial_goals=["car"], available_monthly_contribution=snap.available_contribution_paise // 100)


LIVE_CHAT = ("You have ₹2,099 left each month after covering expenses, EMIs and the emergency‑fund top‑up.\n"
             "- Put about ₹1,200 per month into a liquid‑saving account to keep the emergency‑fund build‑up on track.\n"
             "Invest ₹2,099 a month. That is the amount Advisor works out as safe after your EMIs and the "
             "emergency-fund top-up.")


def test_live_chat_emergency_amount_replaced_by_rule_top_up():
    snap = _snap()
    out = align_amount_sentences(LIVE_CHAT, snap)
    assert "1,200" not in out
    assert "22,667" in out and emergency_fund_line(snap) in out
    assert out.count("Invest ₹2,099 a month") == 1
    assert out.startswith("You have ₹2,099 left each month")


def test_each_topic_keeps_its_own_figures_and_drops_made_up_ones():
    snap = _snap()
    good = ["Set aside ₹22,667 a month for your emergency fund.",
            "Your emergency fund target is ₹3,12,000, six months of ₹52,000 expenses.",
            "Your EMIs of ₹8,000 are 9.4% of your income.",
            "Claim up to ₹1,50,000 under Section 80C.",
            "A 50/30/20 split of ₹85,000 gives needs ₹42,500 and wants ₹25,500.",
            "Your savings rate is 29.4% after EMIs.",
            "Your score is 61 and 20% is the savings target."]
    for g in good:
        assert wrong_role_amounts(g, snap) == [], g
    bad = {"Keep ₹1,200 a month in a liquid fund for emergencies.": [1200],
           "Pay an extra ₹3,000 on your loan each month.": [3000],
           "Your savings rate is 45% after EMIs.": ["percent"],
           "Your EMIs are 18% of income.": ["percent"],
           "Your wants should be ₹12,000 a month.": [12000]}
    for b, want in bad.items():
        assert wrong_role_amounts(b, snap) == want, b


def test_goal_and_tax_amounts_checked_against_their_own_figures():
    snap = _snap()
    extra = {"goal": {10000, 7901}, "tax": {80600}}
    assert wrong_role_amounts("Your car goal needs ₹10,000 a month.", snap, extra) == []
    assert wrong_role_amounts("Your car goal needs ₹14,500 a month.", snap, extra) == [14500]
    assert wrong_role_amounts("Your tax saving estimate is ₹80,600 a year.", snap, extra) == []
    assert wrong_role_amounts("You could save ₹45,000 in tax.", snap, extra) == [45000]
    # An amount from the user's own question may be repeated.
    assert align_amount_sentences("Cutting wants by ₹5,000 frees money for your goal.", snap,
                                  extra, "What if I cut expenses by ₹5,000?").count("5,000") == 1


def test_summary_never_says_the_investing_amount_is_unavailable():
    snap = _snap()
    text = ("Your health score is 61. Your investment contribution is currently unavailable. "
            "Set aside ₹22,667 a month for your emergency fund.")
    out = drop_wrong_role_sentences(text, snap, set())
    assert "unavailable" not in out and "22,667" in out
    none_snap = _snap(income_paise=5200000)  # no room: nothing to invest, sentence not touched by this rule
    assert "unavailable" in (drop_wrong_role_sentences("Your investment amount is unavailable.", none_snap, set()) or "unavailable")


def test_summary_prompt_gives_safe_amount_not_unavailable(monkeypatch):
    import agents.summary_agent as sa
    seen = {}
    monkeypatch.setattr(sa, "call_agent", lambda *a, **k: seen.setdefault("msg", k["user_message"]) and {})
    snap = _snap()
    p = _profile(snap)
    sa.run_summary_agent(p, {"health": {}, "investment": {"total_monthly_investment": None}, "credit": {}})
    msg = seen["msg"]
    assert "Monthly SIP     : Rs 2,099" in msg
    assert "Emergency Top-up: Rs 22,667 a month for about 12 months" in msg
    assert "Monthly SIP     : unavailable" not in msg


def test_health_emergency_card_and_one_top_up_action():
    snap = _snap()
    engine = FinancialHealthEngine().calculate(_profile(snap))
    health = {"priority_actions": [
        "Start emergency fund top-up of ₹22,667/month for 12 months.",
        f"Begin investing ₹{snap.available_contribution_paise // 100:,}/month in a diversified SIP.",
        "Emergency fund: ₹22,667 a month closes the ₹2,72,000 gap in 12 months.",
        "Review credit card usage."],
        "improvement_areas": [{"area": "Emergency Fund", "current": "", "target": "",
                               "action_steps": ["Set aside ₹22,667 a month."]}]}
    results, _, _ = enforce({"health": health}, {}, snap, _profile(snap), engine)
    out = results["health"]
    acts = [a for a in out["priority_actions"] if "22,667" in a]
    assert len(acts) == 1, out["priority_actions"]
    assert "Review credit card usage." in out["priority_actions"]
    area = out["improvement_areas"][0]
    assert area["current"].endswith("40,000 saved")
    assert "3,12,000" in area["target"]


def test_tip_with_made_up_emergency_amount_is_dropped():
    snap = _snap()
    text, changed, _ = clean_tip_text("Move ₹1,200 a month into a liquid fund for emergencies. Review bills.",
                                      snap, None)
    assert changed and text == "Review bills."
