import json
from decimal import Decimal
from engines.advice import (contribution_eligibility, constrain_narratives,
                            withhold_unsupported_projections, projection_availability,
                            snapshot_from_profile)
from backend.core.telemetry import traceable
from utils.llm_brain import call_llm
from agents._llm_json import call_agent, parse_json_reply, money as _money
from intelligence.system_prompts import SUMMARY_AGENT_PROMPT


def build_summary_context(profile, health_result, investment_result, credit_result, stock_result):
    # The legacy RAG formatter requires numeric corpus defaults. Keep nulls
    # and publication constraints in the agent's context instead.
    eligibility = contribution_eligibility(profile=profile)
    return json.dumps(withhold_unsupported_projections(constrain_narratives({
        "health": health_result, "investment": investment_result,
        "credit": credit_result, "projection": projection_availability(profile),
    }, eligibility)), default=str)


def _checked_inputs(profile, health_result, investment_result, credit_result):
    """Health, investment and credit results as the output checker publishes them."""
    import copy
    snapshot = snapshot_from_profile(profile)
    if snapshot is None:
        return health_result, investment_result, credit_result
    try:
        from backend.services.output_guard import enforce
        guarded, _, _ = enforce({"health": copy.deepcopy(health_result),
                                 "investment": copy.deepcopy(investment_result),
                                 "credit": copy.deepcopy(credit_result)},
                                {}, snapshot, profile, copy.deepcopy(health_result))
    except Exception:
        return health_result, investment_result, credit_result
    return (guarded.get("health", health_result), guarded.get("investment", investment_result),
            guarded.get("credit", credit_result))


def _publish(result, profile, health_result, investment_result, credit_result):
    snapshot = snapshot_from_profile(profile)
    if snapshot is not None:
        from backend.services.output_guard import enforce
        guarded, _, _ = enforce({"summary": result, "investment": investment_result,
                                 "health": health_result, "credit": credit_result},
                                {}, snapshot, profile, health_result)
        return guarded["summary"]
    eligibility = contribution_eligibility(profile=profile)
    result = withhold_unsupported_projections(constrain_narratives(result, eligibility))
    unknown_sip = ("total_monthly_investment" in investment_result
                   and investment_result["total_monthly_investment"] is None)
    result.setdefault("key_numbers", {})["recommended_sip"] = (
        None if eligibility.available_paise is None or unknown_sip else
        investment_result.get("total_monthly_investment") if eligibility.eligible else 0)
    result["projection"] = projection_availability(profile)
    return result


@traceable(
    run_type = "chain",
    name     = "summary_agent",
    tags     = ["agent", "summary"]
)
def run_summary_agent(profile: dict, all_results: dict) -> dict:
    """
    Synthesize all agent outputs into executive summary.
    Traced in LangSmith under summary_agent.
    """

    health_result     = all_results.get("health",     {})
    investment_result = all_results.get("investment", {})
    credit_result     = all_results.get("credit",     {})

    # The model sees the same checked figures the summary is later held to, so it
    # cannot quote an amount (such as a removed tax guess) that the checker refuses.
    seen_health, seen_investment, seen_credit = _checked_inputs(
        profile, health_result, investment_result, credit_result)

    context = build_summary_context(
        profile           = profile,
        health_result     = seen_health,
        investment_result = seen_investment,
        credit_result     = seen_credit,
        stock_result      = {}
    )

    monthly_income   = Decimal(str(profile["monthly_income"]))
    monthly_expenses = Decimal(str(profile["monthly_expenses"]))
    monthly_surplus  = monthly_income - monthly_expenses
    goals            = profile.get("financial_goals",  [])

    health_score  = seen_health.get("overall_score", 0)
    health_grade  = seen_health.get("grade",         "N/A")
    total_sip     = seen_investment.get("total_monthly_investment")
    tax_saved     = (seen_investment.get("tax_saving_plan") or {}).get("total_tax_saved_annually")
    emergency_gap = (seen_investment.get("emergency_fund_status") or {}).get("gap_amount", 0)
    tax_line      = (_money(tax_saved) if tax_saved is not None
                     else "not estimated here; do not give a tax saving amount")
    # The checked safe-to-invest amount stands in when the plan carries no total, so the
    # model never reads "unavailable" and tells the user their contribution is unavailable.
    snap = snapshot_from_profile(profile)
    safe_paise = snap.available_contribution_paise if snap is not None else None
    if total_sip is None and safe_paise is not None:
        total_sip = Decimal(safe_paise) / 100
    if total_sip is None:
        sip_line = "not worked out yet; do not mention an investing amount or say it is unavailable"
    else:
        sip_line = f"{_money(Decimal(int(Decimal(str(total_sip)))))} (the estimated amount left for investing after your commitments)"
    topup_line = ""
    if snap is not None and snap.reserve_funding_paise:
        from backend.core.money import months_to_close
        months = months_to_close(snap.emergency_gap_paise, snap.reserve_funding_paise)
        topup_line = (f"\n- Emergency Top-up: {_money(Decimal(round(snap.reserve_funding_paise / 100)))} a month"
                      + (f" for about {months} months" if months else ""))

    top_card = ""
    if seen_credit.get("recommendations"):
        top_card = seen_credit["recommendations"][0].get("card_name", "")

    user_message = f"""
{context}

=== TASK ===
Create a final executive summary synthesizing all agent outputs.

USER OVERVIEW:
- Age             : {profile.get('age')}
- Monthly Income  : {_money(monthly_income)}
- Monthly Surplus : {_money(monthly_surplus)}
- Risk Tolerance  : {profile.get('risk_tolerance')}
- Goals           : {goals}

HEALTH SUMMARY:
- Score           : {health_score}/100 (Grade: {health_grade})
- Strengths       : {seen_health.get('strengths', [])}
- Improvements    : {[a.get('area', '') for a in seen_health.get('improvement_areas', [])]}
- Priority Actions: {seen_health.get('priority_actions', [])}

INVESTMENT SUMMARY:
- Monthly SIP     : {sip_line}
- Projection      : unavailable; inputs and validated assumptions required
- Annual Tax Saved: {tax_line}
- Emergency Gap   : {_money(emergency_gap)}{topup_line}

CREDIT SUMMARY:
- Top Card        : {top_card}
- Strategy        : {seen_credit.get('strategy_note', '')}

INSTRUCTIONS:
1. Explain only known facts; do not invent an investment action when contribution capacity is zero or unavailable
2. Use only supplied amounts, written exactly as above. Do not add, subtract, multiply or total amounts, and do not state any new rupee figure; projections, goal feasibility and retirement targets are unavailable
3. Quick wins must be achievable within 30 days
4. Personalized message may name the user's goals ({goals}) but must not say they are reachable or on track; goal feasibility is not checked
5. Tone must be encouraging
6. If monthly expenses exceed income, closing that gap is priority 1; otherwise, if there is an emergency gap, building the emergency fund is priority 1
7. Do not say how soon or how fast the emergency fund or any goal will be reached (no "soon", "quickly", "in a few months"); the time it takes is not checked
8. Do not say the user is moving, progressing or getting closer toward a goal such as a car, home or retirement; progress toward goals is not checked
9. In India a credit score of 750 or more is good. Do not call 800+ the ideal or the target, and do not call a score of 750 or more weak or below ideal. Name a credit score's band only with these words: Very low 300 to 549, Low 550 to 649, Fair 650 to 749, Good 750 to 900; never call a score below 750 good
10. The only monthly amount to invest is the Monthly SIP above (the safe-to-invest amount). Never tell the user to invest, allocate or put the surplus, the remaining surplus or any other amount into a SIP or investments
11. Never call a SIP, fund, stock or any investment safe, secure, guaranteed or risk-free, and never promise returns; investments can lose value. "Safe to invest" only names the monthly amount the budget allows

Respond in valid JSON only. No extra text. No markdown.
"""

    return call_agent(
        call_llm,
        system_prompt = SUMMARY_AGENT_PROMPT,
        user_message  = user_message,
        max_tokens    = 1500,
        agent_name    = "summary_agent",
        parse         = lambda raw: _parse_response(
            raw, profile, health_result, investment_result, credit_result
        ),
        fallback      = lambda: _fallback_response(profile, health_result, investment_result, credit_result),
    )


def _parse_response(raw, profile, health_result, investment_result, credit_result):
    return parse_json_reply(
        raw,
        lambda data: _publish(data, profile, health_result, investment_result, credit_result),
        lambda: _fallback_response(profile, health_result, investment_result, credit_result),
    )


def _fallback_response(profile, health_result, investment_result, credit_result):
    eligibility = contribution_eligibility(profile=profile)
    income = Decimal(str(profile["monthly_income"]))
    expenses = Decimal(str(profile["monthly_expenses"]))
    surplus = income - expenses
    # A missing projection remains null even when an upstream caller omitted it.
    return _publish({
        "executive_summary": eligibility.reason,
        "health_score": health_result.get("overall_score"),
        "grade": health_result.get("grade", "N/A"),
        "top_priorities": [{"priority": 1, "action": eligibility.reason,
                            "timeline": "this month", "impact": "high"}],
        "quick_wins": ["Review recurring expenses and confirm upcoming commitments."],
        "key_numbers": {
            "monthly_surplus": int(surplus) if surplus == int(surplus) else str(surplus),
            "recommended_sip": (None if eligibility.available_paise is None else
                                investment_result.get("total_monthly_investment") if eligibility.eligible else 0),
            "emergency_fund_gap": investment_result.get("emergency_fund_status", {}).get("gap_amount"),
            "annual_tax_saving": None,
            "projected_corpus_10yr": None,
        },
        "personalized_message": "Confirm your financial inputs before reviewing the next step.",
        "next_review_date": "3 months",
        "parse_error": True,
    }, profile, health_result, investment_result, credit_result)
