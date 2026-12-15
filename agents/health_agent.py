from backend.core.money import rs
import json
from backend.core.telemetry import traceable
from utils.llm_brain import call_llm
from agents._llm_json import call_agent, parse_json_reply
from intelligence.system_prompts import HEALTH_AGENT_PROMPT
from rag.rag_pipeline import build_health_context
from engines.financial_health_engine import FinancialHealthEngine
from engines.credit_bands import GOOD_FROM, band_for, band_phrase


def _generate_detailed_warnings(profile: dict, engine_result: dict) -> list:
    """Generate structured warning payloads for expandable frontend display."""
    warnings = []

    raw            = engine_result.get("raw_metrics", {})
    monthly_income = profile.get("monthly_income", 0)
    monthly_exp    = profile.get("monthly_expenses", 0)
    existing_sav   = profile.get("existing_savings", 0)
    existing_debt  = profile.get("existing_debts", 0)
    credit_score   = profile.get("credit_score")      # None == unknown
    age            = profile.get("age", 30)

    # Amounts in suggested steps must be affordable: never more than the real
    # monthly surplus, and SIP-type steps never more than the canonical
    # available contribution (zero during a deficit).
    # EMIs are paid before anything can be saved, so they come off the surplus too.
    surplus_nonneg = max(0, monthly_income - monthly_exp - (profile.get("monthly_debt_payment") or 0))
    _avail = profile.get("available_monthly_contribution", "unset")
    sip_cap = surplus_nonneg if _avail == "unset" else int(_avail or 0)
    gap_note = "Once your monthly gap is closed, set up an automatic transfer toward your emergency fund."

    savings_rate     = raw.get("savings_rate", 0)
    emergency_months = raw.get("emergency_months", 0)
    dti_ratio        = raw.get("dti_ratio", 0)
    investment_rate  = raw.get("investment_rate", 0)
    emergency_gap    = raw.get("emergency_gap", 0)

    if emergency_months < 1:
        has_some = (existing_sav or 0) > 0
        warnings.append({
            # "No Emergency Fund" only when nothing is saved; a small fund is still a fund.
            "title": "Emergency Fund Under 1 Month" if has_some else "No Emergency Fund",
            "severity": "critical",
            "summary": (f"Your {rs(existing_sav)} saved covers {emergency_months:.1f} months of expenses."
                        if has_some else "You have no emergency savings yet."),
            "detail": (
                f"Your current savings cover only {emergency_months:.1f} months of expenses. "
                f"The recommended minimum is 6 months ({rs(monthly_exp * 6)}). "
                "Without this buffer, any unexpected expense can force you to take expensive debt "
                "or liquidate long-term investments at the wrong time."
            ),
            "impact": (
                f"A sudden {rs(monthly_exp * 2)} expense may push you toward debt costing "
                "12-24% annual interest."
            ),
            "action_steps": [
                "Keep emergency money in a separate, easy-access account.",
                (f"Set up an automatic transfer of {rs(min(-(-max(0, emergency_gap) // 12), surplus_nonneg))} a month "
                 f"(you have {rs(surplus_nonneg)} left after expenses and EMIs)." if surplus_nonneg > 0 else gap_note),
                f"Build up to {rs(round(monthly_exp * 6))} in total over about 12 months.",
                "Pause aggressive equity investing until emergency cushion is ready."
            ],
            "timeline": "Immediate"
        })
    elif emergency_months < 3:
        warnings.append({
            "title": "Emergency Fund Below 3 Months",
            "severity": "high",
            "summary": f"Only {emergency_months:.1f} months covered; target is 6 months.",
            "detail": (
                f"You currently have {rs(existing_sav)} saved, which covers {emergency_months:.1f} months. "
                f"You need another {rs(emergency_gap)} to reach the 6-month benchmark. "
                "This gap increases stress and may derail SIP continuity during volatility."
            ),
            "impact": "Insufficient emergency reserve is a common reason for breaking SIPs during downturns.",
            "action_steps": [
                (f"Add up to {rs(min(round(emergency_gap / 12), surplus_nonneg))}/month to emergency corpus."
                 if surplus_nonneg > 0 else gap_note),
                "Keep this amount in low-risk, high-liquidity instruments.",
                "Do not mix emergency money with regular spending account."
            ],
            "timeline": "Within 3 months"
        })

    if savings_rate < 5:
        warnings.append({
            "title": "Critically Low Savings Rate",
            "severity": "critical",
            "summary": f"You are saving only {savings_rate:.1f}% of income.",
            "detail": (
                f"After expenses and EMIs you have {rs(monthly_income - monthly_exp - (profile.get('monthly_debt_payment') or 0))} "
                "left each month, which is below healthy levels. "
                "A long-term wealth plan generally needs at least 20% savings rate."
            ),
            "impact": "At this pace, retirement and long-term goals may be delayed significantly.",
            "action_steps": [
                "Audit all recurring subscriptions and discretionary spend.",
                "Track expenses for 30 days to identify leaks.",
                f"Target an immediate expense reduction of {rs(round(monthly_income * 0.05))}/month.",
                "Set an automatic transfer to savings on salary day."
            ],
            "timeline": "Immediate"
        })
    elif savings_rate < 10:
        warnings.append({
            "title": "Low Savings Rate",
            "severity": "medium",
            "summary": f"Savings are {savings_rate:.1f}% against a 20%+ target.",
            "detail": (
                f"Current savings of {rs(monthly_income - monthly_exp - (profile.get('monthly_debt_payment') or 0))}/month "
                "(after expenses and EMIs) can be improved. "
                f"Reaching 20% ({rs(round(monthly_income * 0.20))}/month) will materially improve future corpus."
            ),
            "impact": "Even small savings-rate improvements compound strongly over 10+ years.",
            "action_steps": [
                "Cut 2-3 non-essential spend categories.",
                (f"Increase SIP by up to {rs(min(round(monthly_income * 0.05), sip_cap))}/month."
                 if sip_cap > 0 else "Hold new SIPs until your monthly budget has room."),
                "Follow a needs-wants-savings monthly cap."
            ],
            "timeline": "Within 1 month"
        })

    emi = raw.get("monthly_debt_payment")
    if dti_ratio is None:
        warnings.append({
            "title": "Monthly EMI Not Recorded",
            "severity": "medium",
            "summary": f"You owe {rs(existing_debt)} but your monthly EMI is not in your profile.",
            "detail": (
                "Without the monthly payment we cannot tell how much of your income goes to loans, "
                "so the debt part of your score is left out and the amount you can invest is not shown."
            ),
            "impact": "Your score and plan are based on fewer facts until the EMI is added.",
            "action_steps": [
                "Add your total monthly EMIs and card minimum payments in Profile.",
            ],
            "timeline": "This week"
        })
    elif dti_ratio > 50:
        warnings.append({
            "title": "EMIs Take Over Half Your Income",
            "severity": "critical",
            "summary": f"EMIs of {rs(emi)} a month are {dti_ratio:.1f}% of your income.",
            "detail": (
                f"Lenders in India usually want total EMIs below 40-50% of take-home pay; yours are {dti_ratio:.1f}%. "
                f"You still owe {rs(existing_debt)} in total. At this level EMIs crowd out saving and leave "
                "little room if income drops."
            ),
            "impact": "New loans will be hard to get, and a missed EMI quickly hurts your credit score.",
            "action_steps": [
                "List every loan with its interest rate and EMI.",
                "Put any extra money toward the highest-interest loan first (usually credit cards or personal loans).",
                "Avoid new loans until EMIs are below 36% of income.",
                "Use bonuses for part-prepayment of the costliest loan."
            ],
            "timeline": "Immediate priority"
        })
    elif dti_ratio > 36:
        warnings.append({
            "title": "EMIs Are On The High Side",
            "severity": "medium",
            "summary": f"EMIs are {dti_ratio:.1f}% of income; a comfortable level is below 36%.",
            "detail": (f"You pay {rs(emi)} a month in EMIs. That is manageable, but it limits how much you can "
                       "save and invest each month."),
            "impact": "A high EMI share can lower loan eligibility and make emergencies harder to absorb.",
            "action_steps": [
                "Avoid adding new loans for the next 12 months.",
                "Make lump-sum prepayments on the costliest loan when you can.",
                "Aim to bring EMIs below 36% of income over 12-18 months."
            ],
            "timeline": "12-18 months"
        })

    if credit_score is None:
        pass   # unknown stays unknown: no credit warning is invented
    elif credit_score < 650:
        warnings.append({
            "title": ("Very Low Credit Score" if credit_score < 550 else "Low Credit Score"),
            "severity": "critical",
            "summary": f"Credit score is {credit_score}, below 650 ({band_phrase(credit_score) or 'outside the 300 to 900 range'}).",
            "detail": (
                "This score can lead to lower approval odds and higher borrowing rates for major loans. "
                "Each lender sets its own rules."
            ),
            "impact": "A higher interest rate over long tenures can increase total repayment substantially.",
            "action_steps": [
                "Pay all card dues in full and on time.",
                "Keep utilization below 30%.",
                "Check credit report for errors and disputes.",
                "Avoid new credit applications for 6 months."
            ],
            "timeline": "6-12 months"
        })
    elif credit_score < 700:
        warnings.append({
            "title": "Fair Credit Score",
            "severity": "medium",
            "summary": f"Credit score is {credit_score} ({band_phrase(credit_score)}); 750 or more is generally seen as good in India.",
            "detail": "Lenders may offer less favourable terms in this band. Each lender sets its own rules.",
            "impact": "A higher score can help with loan and card terms, though nothing is promised.",
            "action_steps": [
                "Pay statement balances in full each month.",
                "Maintain low utilization.",
                "Monitor report and correct inaccuracies."
            ],
            "timeline": "6-9 months"
        })

    if investment_rate < 5 and age < 50:
        warnings.append({
            "title": "Not Investing Meaningfully Yet",
            "severity": "medium",
            "summary": f"Your investments so far are {investment_rate:.1f}% of a year's income.",
            "detail": (
                f"At age {age}, delaying investments reduces the compounding runway significantly. "
                "Starting with a smaller SIP now is usually better than waiting to invest more later."
            ),
            "impact": "Late starts can require much higher monthly amounts to reach the same target corpus.",
            "action_steps": [
                "Start with a basic index-fund SIP.",
                (f"Set a starting SIP of up to {rs(min(round(monthly_income * 0.10), sip_cap))}/month."
                 if sip_cap > 0 else "Start a SIP only once your monthly budget has room."),
                "Automate debit on salary date."
            ],
            "timeline": "This week"
        })

    return warnings


@traceable(
    run_type = "chain",
    name     = "health_agent",
    tags     = ["agent", "health"]
)
def _emergency_topup_text(metrics: dict) -> str:
    """The app's own monthly emergency-fund top-up: the gap spread over 12 months, rounded up."""
    gap = metrics.get("emergency_gap") or 0
    if gap <= 0:
        return "none needed (6 months already covered)"
    top = -(-int(round(gap)) // 12)
    months = -(-int(round(gap)) // top)
    return f"{rs(top)}/month, closing the {rs(gap)} gap in about {months} months"


def _safe_to_invest_text(profile: dict) -> str:
    """The checked monthly amount that is safe to invest (after EMIs, the emergency top-up and a buffer)."""
    avail = profile.get("available_monthly_contribution", "unset")
    if avail == "unset" or avail is None:
        return "not worked out (do not suggest an investing amount)"
    if int(avail) <= 0:
        return "₹0/month (do not suggest investing now)"
    return f"{rs(int(avail))}/month"


def run_health_agent(profile: dict) -> dict:
    """
    Calculate financial health score and provide advice.
    Traced in LangSmith under health_agent.
    """

    # Engine calculates all metrics
    engine        = FinancialHealthEngine()
    engine_result = engine.calculate(profile)
    improvements  = engine.get_improvement_suggestions(profile)

    metrics     = engine_result["raw_metrics"]
    comp_scores = engine_result["component_scores"]
    overall     = engine_result["overall_score"]
    grade       = engine_result["grade"]
    budget      = engine_result["budget_suggestion"]

    context = build_health_context(profile)
    monthly_income   = profile.get("monthly_income",   0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    credit_score     = profile.get("credit_score")        # None == unknown
    age              = profile.get("age",              30)
    goals            = profile.get("financial_goals",  [])
    employment       = profile.get("employment_type",  "salaried")
    risk             = profile.get("risk_tolerance",   "moderate")

    user_message = f"""
{context}

=== ENGINE PRE-CALCULATED RESULTS (use these exact numbers) ===

OVERALL SCORE    : {overall}/100
GRADE            : {grade}

COMPONENT SCORES:
- Savings Rate   : {comp_scores['savings_rate']}/25   — current {metrics['savings_rate']:.1f}% — benchmark 20%+
- Emergency Fund : {comp_scores['emergency_fund']}/25  — current {metrics['emergency_months']:.1f} months — benchmark 6 months
- EMI load       : {('unknown (EMI not declared; excluded from score)' if comp_scores['debt_ratio'] is None else str(comp_scores['debt_ratio']) + '/25')}      — EMIs are {('unknown' if metrics['dti_ratio'] is None else format(metrics['dti_ratio'], '.1f') + '%')} of monthly income — benchmark below 36% (debt still owed is {metrics['debt_balance_ratio']:.1f}% of a year's income; context only)
- Investments    : {comp_scores['investment_rate']}/15  — invested so far {metrics['investment_rate']:.1f}% of a year's income — benchmark 20%+
- Credit Score   : {('unknown (excluded from score)' if comp_scores['credit_score'] is None else str(comp_scores['credit_score']) + '/10')}    — current {credit_score if credit_score is not None else 'unknown'}{(' (' + band_phrase(credit_score) + ')') if band_phrase(credit_score) else ''} — 800+ for full points (750+ is good); typed by the user, not checked with a bureau

RAW METRICS:
- Monthly Surplus  : {rs(metrics['monthly_surplus'])}
- Emergency Gap    : {rs(metrics['emergency_gap'])}
- Emergency Needed : {rs(metrics['emergency_needed'])}
- Emergency Top-up : {_emergency_topup_text(metrics)}
- Safe to Invest   : {_safe_to_invest_text(profile)}

BUDGET SPLIT (50/20/30 India Rule):
- Needs (50%)          : {rs(budget['needs'])}/month
- Wants (20%)          : {rs(budget['wants'])}/month
- Savings + Invest(30%): {rs(budget['savings_investments'])}/month

USER PROFILE:
- Age              : {age}
- Employment       : {employment}
- Risk Tolerance   : {risk}
- Financial Goals  : {goals}
- Monthly Income   : {rs(monthly_income)}
- Monthly Expenses : {rs(monthly_expenses)}

PRE-IDENTIFIED IMPROVEMENT AREAS:
{json.dumps([i['area'] for i in improvements], indent=2)}

INSTRUCTIONS:
1. Use the EXACT scores provided — do not recalculate
2. Identify 2 strengths from the highest scoring components
3. Convert improvement areas into detailed advice with rupee amounts
4. Priority actions must be specific with rupee amounts and timelines
5. Budget suggestion must use the 50/20/30 numbers provided above
6. Tone must be encouraging
7. Describe the credit score only with the band word given above; do not call a score below 750 good, and do not call 800+ ideal or a target
8. For the emergency fund, use only the Emergency Top-up amount and months given above; never another monthly amount or number of months
9. For investing, use only the Safe to Invest amount given above; never another monthly investing amount, and never tell the user to move money from Wants or anywhere else into investments beyond it

Respond in valid JSON only. No extra text. No markdown.
"""

    return call_agent(
        call_llm,
        system_prompt = HEALTH_AGENT_PROMPT,
        user_message  = user_message,
        max_tokens    = 2000,
        agent_name    = "health_agent",
        parse         = lambda raw: _parse_response(raw, profile, engine_result, improvements, budget),
        fallback      = lambda: _fallback_response(profile, engine_result, improvements, budget),
    )


def _parse_response(
    raw:           str,
    profile:       dict,
    engine_result: dict,
    improvements:  list,
    budget:        dict
) -> dict:
    def on_parsed(result: dict) -> dict:
        # Always inject engine scores for accuracy
        result["overall_score"]      = engine_result["overall_score"]
        result["grade"]              = engine_result["grade"]
        result["component_scores"]   = engine_result["component_scores"]
        result["components"]         = engine_result.get("components", {})
        result["raw_metrics"]        = engine_result.get("raw_metrics", {})
        result["detailed_warnings"]  = _generate_detailed_warnings(profile, engine_result)
        return result

    return parse_json_reply(
        raw, on_parsed,
        lambda: _fallback_response(profile, engine_result, improvements, budget),
    )


def _fallback_response(
    profile:       dict,
    engine_result: dict,
    improvements:  list,
    budget:        dict
) -> dict:
    monthly_income = profile.get("monthly_income",   0)
    credit_score   = profile.get("credit_score")          # None == unknown

    overall     = engine_result["overall_score"]
    grade       = engine_result["grade"]
    comp_scores = engine_result["component_scores"]
    metrics     = engine_result["raw_metrics"]
    components  = engine_result["components"]

    strengths = []
    if metrics["savings_rate"]    >= 20: strengths.append(f"Strong savings rate of {metrics['savings_rate']:.1f}%")
    if metrics["emergency_months"] >= 6: strengths.append(f"Emergency fund fully funded at {metrics['emergency_months']:.1f} months")
    if metrics["dti_ratio"] is not None and metrics["dti_ratio"] < 20 and metrics.get("monthly_debt_payment"):
        strengths.append(f"Loan EMIs are light at {metrics['dti_ratio']:.1f}% of income")
    if credit_score is not None and credit_score >= GOOD_FROM:
        strengths.append(f"Credit score of {credit_score} is in the Good band ({band_for(credit_score)['range']})"
                         if band_for(credit_score) else f"Credit score of {credit_score} is good")
    if metrics["investment_rate"]  >= 15: strengths.append(f"Investments already worth {metrics['investment_rate']:.1f}% of a year's income")

    if not strengths:
        strengths = [
            "You are tracking your finances — that is the first step",
            "Awareness is the foundation of financial improvement"
        ]

    priority_actions = []
    shortfall = metrics.get("monthly_shortfall", 0)
    if shortfall > 0:
        priority_actions.append(
            f"Expenses exceed income by {rs(shortfall)}/month — reduce spending or raise income "
            "before starting any new investment"
        )
    if metrics["emergency_gap"] > 0 and shortfall <= 0:
        # Never more than is left after expenses and EMIs (the same cap the warnings use).
        room = max(0, monthly_income - profile.get("monthly_expenses", 0) - (profile.get("monthly_debt_payment") or 0))
        monthly = min(-(-metrics["emergency_gap"] // 12), room)
        priority_actions.append(
            f"Build emergency fund — save {rs(monthly)}/month "
            f"in an easy-access savings account until {rs(metrics['emergency_gap'])} gap is filled"
            if monthly > 0 else
            "Build emergency fund — once money is left after expenses and EMIs, keep it "
            f"in an easy-access savings account until the {rs(metrics['emergency_gap'])} gap is filled"
        )
    if metrics["savings_rate"] < 20 and shortfall <= 0:
        # The savings rate counts EMIs as spent, so the gap to 20% does too.
        gap = max(0, round(monthly_income * 0.20) - round(monthly_income - profile.get("monthly_expenses", 0)
                                                         - (profile.get("monthly_debt_payment") or 0)))
        if gap > 0:
            priority_actions.append(f"Increase savings rate to 20% — reduce spending by {rs(gap)}/month")
    # Investment instructions (SIPs, funds, tax-saving) belong to Portfolio, which gates them on eligible capacity.
    if credit_score is not None and credit_score < GOOD_FROM:
        priority_actions.append(f"Credit score {credit_score} is in the {(band_for(credit_score) or {}).get('label', 'lower')} band "
                                "(750+ is good) — pay card bills in full and on time every month")

    if not priority_actions:
        priority_actions = [
            "Continue financial discipline — you are on the right track",
            "Keep your income and spending entries up to date so the figures stay current",
            "Review the nominee details on your accounts and policies"
        ]

    return {
        "overall_score":   overall,
        "grade":           grade,
        "components":      components,
        "raw_metrics":     metrics,
        "strengths":       strengths[:2],
        "improvement_areas": improvements[:3],
        "monthly_budget_suggestion": {
            "needs":               budget["needs"],
            "wants":               budget["wants"],
            "savings_investments": budget["savings_investments"],
            "note":                budget["note"]
        },
        "priority_actions": priority_actions[:3],
        "detailed_warnings": _generate_detailed_warnings(profile, engine_result),
        "parse_error":      False
    }