from backend.core.money import rs
import json
from backend.core.telemetry import traceable
from utils.llm_brain import call_llm
from agents._llm_json import call_agent, parse_json_reply
from intelligence.system_prompts import OPTIMIZER_AGENT_PROMPT


@traceable(
    run_type = "chain",
    name     = "optimizer_agent",
    tags     = ["agent", "optimizer"]
)
def run_optimizer_agent(
    profile:          dict,
    investment_result: dict,
    health_result:    dict
) -> dict:
    """
    Find portfolio optimization opportunities.
    Traced in LangSmith under optimizer_agent.
    """

    if investment_result.get("total_monthly_investment") is None:
        return {"status": "unavailable", "reason_code": "monthly_sip_unknown",
                "reason": "Confirm the missing investment inputs before reviewing optimization advice.",
                "missing_inputs": ["total_monthly_investment"],
                "optimization_opportunities": [], "tax_saving_suggestions": [],
                "rebalancing_needed": False, "rebalancing_actions": [],
                "total_optimization_value": None}

    monthly_income   = profile.get("monthly_income",       0)
    monthly_expenses = profile.get("monthly_expenses",     0)
    existing_savings = profile.get("existing_savings",     0)
    existing_invest  = profile.get("existing_investments", 0)
    age              = profile.get("age",                  30)
    risk             = profile.get("risk_tolerance",       "moderate")
    employment       = profile.get("employment_type",      "salaried")
    goals            = profile.get("financial_goals",      [])
    monthly_surplus  = monthly_income - monthly_expenses

    tax_plan      = investment_result.get("tax_saving_plan",      {})
    current_alloc = investment_result.get("portfolio_allocation", {})
    total_sip     = investment_result.get("total_monthly_investment", 0)
    sip_plan      = investment_result.get("monthly_sip_plan",     [])
    health_score  = health_result.get("overall_score",            0)
    improvements  = health_result.get("improvement_areas",        [])

    tax_bracket      = 0.30 if monthly_income > 100000 else 0.20 if monthly_income > 50000 else 0.05
    current_80c      = tax_plan.get("section_80C",      {}).get("amount", 0)
    remaining_80c    = max(0, 150000 - current_80c)
    current_nps      = tax_plan.get("section_80CCD_1B", {}).get("amount", 0)
    remaining_nps    = max(0, 50000 - current_nps)
    potential_80c    = round(remaining_80c * tax_bracket)
    potential_nps    = round(remaining_nps * tax_bracket)
    direct_plan_save = round(existing_invest * 0.01)

    user_message = f"""
=== USER FINANCIAL PROFILE ===
Age                    : {age}
Employment             : {employment}
Monthly Income         : {rs(monthly_income)}
Monthly Surplus        : {rs(monthly_surplus)}
Existing Savings       : {rs(existing_savings)}
Existing Investments   : {rs(existing_invest)}
Risk Tolerance         : {risk}
Financial Goals        : {goals}

=== CURRENT INVESTMENT PLAN ===
Portfolio Allocation   : {json.dumps(current_alloc)}
Monthly SIP Total      : {rs(total_sip)}
Health Score           : {health_score}/100

=== TAX SAVING ANALYSIS ===
Tax Bracket            : {int(tax_bracket * 100)}%
Current 80C Used       : {rs(current_80c)}
80C Remaining Limit    : {rs(remaining_80c)}
Potential 80C Saving   : {rs(potential_80c)}
Current NPS (80CCD 1B) : {rs(current_nps)}
NPS Remaining Limit    : {rs(remaining_nps)}
Potential NPS Saving   : {rs(potential_nps)}

=== DIRECT PLAN OPPORTUNITY ===
Existing Investments   : {rs(existing_invest)}
Estimated Saving       : {rs(direct_plan_save)}/year (1% expense ratio difference)

=== IMPROVEMENT AREAS ===
{json.dumps([i.get('area', '') for i in improvements], indent=2)}

=== TASK ===
Find all optimization opportunities with specific rupee benefits.

CHECK FOR:
1. 80C gap — fully utilizing Rs 1,50,000 limit?
2. NPS 80CCD(1B) — extra Rs 50,000 deduction?
3. 80D — health insurance for Rs 25,000 deduction?
4. Whether existing mutual funds are direct plans (plan type is not recorded; say "check whether")
5. SIP step-up when income rises

Only mention products listed above in the profile. Do not assume FDs, ULIPs, credit cards or regular plans,
do not tell the user to sell or exit anything, and do not promise any return or interest rate.

Respond in valid JSON only. No extra text. No markdown.
"""

    fallback_args = (
        profile, remaining_80c, remaining_nps,
        potential_80c, potential_nps,
        direct_plan_save, current_alloc, investment_result
    )
    return call_agent(
        call_llm,
        system_prompt = OPTIMIZER_AGENT_PROMPT,
        user_message  = user_message,
        max_tokens    = 1500,
        agent_name    = "optimizer_agent",
        parse         = lambda raw: _parse_response(raw, *fallback_args),
        fallback      = lambda: _fallback_response(*fallback_args),
    )


def _parse_response(raw, profile, remaining_80c, remaining_nps,
                    potential_80c, potential_nps, direct_plan_save,
                    current_alloc, investment_result):
    return parse_json_reply(raw, lambda data: data, lambda: _fallback_response(
        profile, remaining_80c, remaining_nps,
        potential_80c, potential_nps,
        direct_plan_save, current_alloc, investment_result
    ))


def _fallback_response(profile, remaining_80c, remaining_nps,
                       potential_80c, potential_nps, direct_plan_save,
                       current_alloc, investment_result):
    monthly_income   = profile.get("monthly_income",   0)
    existing_invest  = profile.get("existing_investments", 0)
    existing_savings = profile.get("existing_savings", 0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    employment       = profile.get("employment_type",  "salaried")
    tax_bracket      = 0.30 if monthly_income > 100000 else 0.20 if monthly_income > 50000 else 0.05

    emergency_needed  = monthly_expenses * 6
    liquid_fund_gain  = round(existing_savings * 0.03)
    opportunities     = []

    if remaining_80c > 0:
        opportunities.append({
            "area":                  "Section 80C Tax Saving",
            "current_state":         f"{rs(150000 - remaining_80c)} of Rs 1,50,000 used",
            "optimized_state":       f"Invest {rs(remaining_80c)} more in ELSS or PPF",
            "annual_benefit_rupees": round(potential_80c),
            "complexity":            "easy",
            "steps": [
                f"Start ELSS SIP of {rs(round(remaining_80c/12))}/month",
                "Or deposit lumpsum in PPF before March 31",
                "Choose the direct plan of an ELSS fund; compare yearly charges, not just recent returns"
            ]
        })

    if remaining_nps > 0 and employment == "salaried":
        opportunities.append({
            "area":                  "NPS Section 80CCD(1B) Extra Deduction",
            "current_state":         f"{rs(50000 - remaining_nps)} of Rs 50,000 used",
            "optimized_state":       f"Invest {rs(remaining_nps)} in NPS Tier 1",
            "annual_benefit_rupees": round(potential_nps),
            "complexity":            "easy",
            "steps": [
                "Open NPS at nps.proteantech.in",
                f"Invest {rs(round(remaining_nps/12))}/month via auto-debit",
                "Choose LC75 lifecycle fund if below 40 years"
            ]
        })

    if monthly_income > 30000:
        opportunities.append({
            "area":                  "Section 80D Health Insurance",
            "current_state":         "Health insurance deduction not accounted for",
            "optimized_state":       "Buy family floater — Rs 25,000 deduction",
            "annual_benefit_rupees": round(25000 * tax_bracket),
            "complexity":            "easy",
            "steps": [
                "Buy 10 lakh family floater health insurance",
                "Compare cover, waiting periods and claim settlement record across insurers",
                "Premium of Rs 15,000-25,000 qualifies for 80D"
            ]
        })

    if existing_invest > 50000:
        opportunities.append({
            "area":                  "Check Whether Your Mutual Funds Are Direct Plans",
            "current_state":         f"{rs(existing_invest)} invested; plan type not recorded",
            "optimized_state":       "direct plans, which usually cost 0.5-1% a year less than regular plans",
            "annual_benefit_rupees": round(direct_plan_save),
            "complexity":            "easy",
            "steps": [
                "Download your consolidated account statement (CAS) from MF Central, CAMS or KFintech",
                "Look for 'Regular' in each fund's name; 'Direct' plans have lower yearly charges",
                "Before switching, check any exit load and the gains you would book on the units you sell"
            ]
        })

    if existing_savings > 50000 and existing_savings < emergency_needed:
        # The emergency fund is still short of six months of expenses: building it comes first,
        # so the advice is about that, not about moving it into an investment.
        opportunities.append({
            "area":                  "Finish Building Your Emergency Fund",
            "current_state":         f"{rs(existing_savings)} saved; six months of expenses is {rs(emergency_needed)}",
            "optimized_state":       f"{rs(emergency_needed - existing_savings)} more, kept in an easy-access savings account",
            "annual_benefit_rupees": 0,
            "complexity":            "easy",
            "steps": [
                "Keep this money in an easy-access savings account while you build it",
                f"Add to it until it reaches {rs(emergency_needed)}, six months of expenses",
                "Finish this before investing"
            ]
        })
    elif existing_savings > 50000:
        opportunities.append({
            "area":                  "Move Emergency Fund to a Liquid or Overnight Fund",
            "current_state":         f"{rs(existing_savings)} in savings account at 3.5%",
            "optimized_state":       "Move to a liquid fund at 6.5-7%",
            "annual_benefit_rupees": liquid_fund_gain,
            "complexity":            "easy",
            "steps": [
                "Keep 1 month expenses in savings for instant access",
                f"Move {rs(max(0, existing_savings - monthly_expenses))} to a liquid or overnight fund (direct plan)",
                "Redemption hits bank in 1 business day"
            ]
        })

    from rag.retriever import get_portfolio_allocation
    target_alloc      = get_portfolio_allocation(profile)
    needs_rebalancing = False
    rebalancing_actions = []

    for asset in ["equity", "debt", "gold"]:
        current_pct = current_alloc.get(asset, 0)
        target_pct  = target_alloc.get(asset, 0)
        if abs(current_pct - target_pct) >= 5:
            needs_rebalancing = True
            direction = "reduce" if current_pct > target_pct else "increase"
            rebalancing_actions.append(
                f"{direction.capitalize()} {asset} from {current_pct}% to {target_pct}%"
            )

    total_benefit = sum(o["annual_benefit_rupees"] for o in opportunities)

    return {
        "optimization_opportunities": opportunities,
        "tax_saving_suggestions": [
            {"section": "80C",      "action": f"Invest {rs(remaining_80c)} in ELSS/PPF",
             "max_deduction": 150000, "tax_saved_at_30_percent": round(remaining_80c * 0.30)},
            {"section": "80CCD(1B)","action": f"Invest {rs(remaining_nps)} in NPS Tier 1",
             "max_deduction": 50000,  "tax_saved_at_30_percent": round(remaining_nps * 0.30)},
            {"section": "80D",      "action": "Buy health insurance — Rs 25,000 premium",
             "max_deduction": 25000,  "tax_saved_at_30_percent": 7500}
        ],
        "rebalancing_needed":    needs_rebalancing,
        "rebalancing_actions":   rebalancing_actions,
        "switch_to_direct_plans":existing_invest > 50000,
        "direct_plan_annual_saving": round(direct_plan_save),
        "total_optimization_value":  f"{rs(total_benefit)} potential annual benefit",
        "parse_error": False
    }
