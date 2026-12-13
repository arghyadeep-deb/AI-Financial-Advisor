from backend.core.money import rs
import json
from decimal import Decimal
from rag.credit_spend import unknown_credit_spend
from rag.retriever import (
    retrieve_credit_cards,
    retrieve_investments,
    retrieve_stocks,
    get_portfolio_allocation,
    calculate_health_metrics
)
from rag.kb_loader import (
    load_systematic_rules,
    get_credit_card_rules,
    get_investment_rules,
    get_budget_rules,
    get_common_mistakes
)


# ─── Credit Card Context Builder ─────────────────────────────────────────────

def build_credit_card_context(profile: dict) -> str:
    """
    Build full context string for credit card agent.
    Includes eligible cards + rules + user spend pattern.
    """
    credit_spend = profile.get("monthly_credit_spend")
    if credit_spend is None:
        unavailable = unknown_credit_spend()
        return "=== CREDIT ANALYSIS UNAVAILABLE ===\n" + json.dumps(unavailable)
    credit_spend = Decimal(str(credit_spend))
    cards        = retrieve_credit_cards(profile, top_k=6)
    cc_rules     = get_credit_card_rules()
    monthly_income = profile.get("monthly_income", 0)
    categories     = profile.get("top_spend_categories", [])

    # ── Format Cards ─────────────────────────────────────────────────────
    cards_json = json.dumps(cards, indent=2)

    # ── Key Rules Summary ─────────────────────────────────────────────────
    fees     = cc_rules.get("fees_and_charges", {})
    interest = cc_rules.get("interest_rates", {})
    rewards  = cc_rules.get("reward_rules", {})
    lounge   = cc_rules.get("lounge_access_rules", {})
    forex    = cc_rules.get("forex_rules", {})

    context = f"""
=== USER FINANCIAL PROFILE ===
Monthly Income       : {rs(monthly_income)}
Monthly Credit Spend : {rs(credit_spend)}
Annual Credit Spend  : {rs(credit_spend * 12)}
Top Spend Categories : {categories}

=== ELIGIBLE CREDIT CARDS (Pre-filtered for income {rs(monthly_income)}/month) ===
{cards_json}

=== CREDIT CARD RULES AND CHARGES ===
Redemption Fee       : Rs {fees.get('redemption_fee', {}).get('amount', 99)} + GST per event
Forex Markup Avg     : {forex.get('average_markup_percent', 3.5)}%
APR Range            : {interest.get('apr_range_percent', {}).get('minimum', 42)}% to {interest.get('apr_range_percent', {}).get('maximum', 49.36)}%
DCC Fee              : {fees.get('dcc_fee_percent', {}).get('rate', 1)}% on international INR transactions
Rent Payment Fee     : {fees.get('rent_payment_fee_percent', {}).get('rate', 1)}%
Late Payment Max     : Rs {cc_rules.get('late_payment_penalties', {}).get('maximum_penalty', 1300)}

=== 2025-2026 KEY DEVALUATIONS TO MENTION ===
{json.dumps(rewards.get('devaluations_2025_2026', []), indent=2)}

=== LOUNGE ACCESS INSIGHT ===
{lounge.get('unused_percent_statistic', 45)}% of cardholders never use lounge access.
Spend unlock range: Rs {lounge.get('spend_unlock_range', {}).get('minimum', 5000)} to Rs {lounge.get('spend_unlock_range', {}).get('maximum', 75000)}

=== NRY FORMULA ===
Net Reward Yield = (Sum of CategorySpend x RewardRate) - AnnualFee / TotalAnnualSpend
Use this to calculate actual return for user's spending pattern.
"""
    return context


# ─── Brief item views ─────────────────────────────────────────────────────────
# Groq's free tier refuses a whole request (HTTP 413) when the prompt plus the
# reply budget passes its per-minute token limit, so the agent gets short
# summaries of each instrument and stock instead of the full knowledge-base
# entries (pros, cons, long tax notes and so on).

def _clip(value, limit: int):
    text = value if isinstance(value, str) else ", ".join(str(v) for v in value) if isinstance(value, list) else str(value)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _brief_investment(item: dict) -> dict:
    out = {k: item[k] for k in ("name", "category", "risk_level", "expected_return_percent",
                                "liquidity", "min_investment") if k in item}
    if "time_horizon" in item:
        out["time_horizon"] = _clip(item["time_horizon"], 60)
    if item.get("instruments"):
        out["instruments"] = _clip(item["instruments"][:4], 140)
    if item.get("tax_saving_strategy"):
        out["tax_note"] = _clip(item["tax_saving_strategy"], 120)
    return out


def _brief_stock(item: dict) -> dict:
    out = {k: item[k] for k in ("company", "ticker", "sector", "market_cap_category", "risk_level",
                                "long_term_growth_score") if k in item}
    for key, limit in (("ideal_holding_period", 60), ("investment_style", 60), ("why_invest", 160)):
        if item.get(key):
            out[key] = _clip(item[key], limit)
    if item.get("key_risks"):
        out["main_risk"] = _clip(item["key_risks"][0], 100)
    return out


def _compact_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# ─── Investment Context Builder ───────────────────────────────────────────────

def build_investment_context(profile: dict) -> str:
    """
    Build full context string for investment agent.
    Includes recommended instruments + allocation + rules.
    """
    investments    = retrieve_investments(profile, top_k=5)
    allocation     = get_portfolio_allocation(profile)
    inv_rules      = get_investment_rules()
    rules          = load_systematic_rules()
    budget_rules   = get_budget_rules()

    monthly_income   = profile.get("monthly_income", 0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    existing_savings = profile.get("existing_savings", 0)
    existing_invest  = profile.get("existing_investments", 0)
    existing_debts   = profile.get("existing_debts", 0)
    age              = profile.get("age", 30)
    risk             = profile.get("risk_tolerance", "moderate")
    horizon          = profile.get("investment_horizon", "long")
    goals            = profile.get("financial_goals", [])
    employment       = profile.get("employment_type", "salaried")

    monthly_surplus   = monthly_income - monthly_expenses
    emergency_needed  = monthly_expenses * inv_rules.get("recommended_emergency_fund_months", 6)
    emergency_gap     = max(0, emergency_needed - existing_savings)

    sip_rules  = rules.get("sip_rules", {})
    min_sip    = monthly_income * sip_rules.get("minimum_sip_percent_income", 10) / 100
    rec_sip    = monthly_income * sip_rules.get("recommended_sip_percent_income", 20) / 100
    agg_sip    = monthly_income * sip_rules.get("aggressive_sip_percent_income", 30) / 100

    investments_json = "\n".join(_compact_json(_brief_investment(i)) for i in investments)
    allocation_json  = _compact_json(allocation)

    context = f"""
=== USER FINANCIAL PROFILE ===
Age                  : {age}
Employment           : {employment}
Risk Tolerance       : {risk}
Investment Horizon   : {horizon}
Financial Goals      : {goals}

=== KEY NUMBERS ===
Monthly Income       : {rs(monthly_income)}
Monthly Expenses     : {rs(monthly_expenses)}
Monthly Surplus      : {rs(monthly_surplus)}
Existing Savings     : {rs(existing_savings)}
Existing Investments : {rs(existing_invest)}
Existing Debts       : {rs(existing_debts)}

=== EMERGENCY FUND STATUS ===
Required (6 months expenses) : {rs(emergency_needed)}
Current Savings              : {rs(existing_savings)}
Gap to Fill                  : {rs(emergency_gap)}
Action Required              : {"YES - Build emergency fund first" if emergency_gap > 0 else "NO - Emergency fund is adequate"}

=== RECOMMENDED PORTFOLIO ALLOCATION ===
(Blended: 60% age-based + 40% risk-based for Age {age}, Risk {risk})
{allocation_json}

=== SIP TARGETS ===
Minimum SIP (10% income)     : {rs(min_sip)}/month
Recommended SIP (20% income) : {rs(rec_sip)}/month
Aggressive SIP (30% income)  : {rs(agg_sip)}/month
Available for Investment      : {rs(monthly_surplus)}/month

=== RECOMMENDED INVESTMENT INSTRUMENTS ===
(Pre-filtered for risk={risk}, horizon={horizon}, age={age})
{investments_json}

=== INVESTMENT RULES ===
Max single stock allocation  : {inv_rules.get('max_single_stock_allocation_percent', 10)}%
Max sector allocation        : {inv_rules.get('max_sector_percent', 25)}%
Max crypto allocation        : {inv_rules.get('max_crypto_allocation_percent', 5)}%
Max alternative investments  : {inv_rules.get('max_alternative_investment_percent', 10)}%

=== TAX SAVING OPPORTUNITIES ===
Section 80C limit            : Rs 1,50,000 (ELSS, PPF, EPF principal)
Section 80CCD(1B) NPS        : Additional Rs 50,000 over 80C limit
Section 80D health insurance : Rs 25,000 (self+family), Rs 50,000 (senior citizens)
LTCG equity threshold        : Rs 1,25,000 per year tax free
"""
    return context


# ─── Stock Context Builder ────────────────────────────────────────────────────

def build_stock_context(profile: dict) -> str:
    """
    Build full context string for stock agent.
    Includes recommended stocks + allocation rules.
    """
    stocks         = retrieve_stocks(profile, top_k=6)
    allocation     = get_portfolio_allocation(profile)
    inv_rules      = get_investment_rules()

    monthly_income   = profile.get("monthly_income", 0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    monthly_surplus  = monthly_income - monthly_expenses
    existing_invest  = profile.get("existing_investments", 0)
    risk             = profile.get("risk_tolerance", "moderate")
    horizon          = profile.get("investment_horizon", "long")
    goals            = profile.get("financial_goals", [])

    equity_percent = allocation.get("equity", 60)
    equity_amount  = existing_invest * equity_percent / 100

    stocks_json = "\n".join(_compact_json(_brief_stock(i)) for i in stocks)

    context = f"""
=== USER STOCK INVESTMENT PROFILE ===
Risk Tolerance       : {risk}
Investment Horizon   : {horizon}
Financial Goals      : {goals}
Monthly Surplus      : {rs(monthly_surplus)}
Existing Investments : {rs(existing_invest)}
Equity Allocation    : {equity_percent}% = {rs(equity_amount)}

=== RECOMMENDED STOCKS AND ETFS ===
(Pre-filtered for risk={risk}, horizon={horizon})
{stocks_json}

=== STOCK INVESTMENT RULES ===
Max single stock     : {inv_rules.get('max_single_stock_allocation_percent', 10)}% of equity portfolio
Max single sector    : 25% of equity portfolio
Min stocks for diversification : 15 stocks
Always include       : At least 1 Nifty 50 index fund as core holding

=== PORTFOLIO CONSTRUCTION GUIDANCE ===
Core Holdings (50-60%)  : Nifty 50 Index Fund + Large Cap Quality Stocks
Satellite Holdings (30%): Mid Cap Funds or Stocks
International (10-20%)  : US S&P 500 ETF or Nasdaq 100 ETF
Gold (5-10%)            : Sovereign Gold Bonds preferred

=== LTCG TAX RULES ===
Short Term (under 1 year) : 20% tax on gains
Long Term (over 1 year)   : 12.5% on gains above Rs 1,25,000 per year
Strategy                  : Hold stocks minimum 1 year to get LTCG benefit
Annual LTCG Harvesting    : Book Rs 1,25,000 profit every year to use tax free limit

=== DISCLAIMER ===
Stocks are subject to market risk.
Past performance does not guarantee future returns.
Please consult a SEBI registered investment advisor before investing.
"""
    return context


# ─── Financial Health Context Builder ────────────────────────────────────────

def build_health_context(profile: dict) -> str:
    """
    Build full context string for health agent.
    Includes pre-calculated metrics + benchmarks.
    """
    metrics        = calculate_health_metrics(profile)
    rules          = load_systematic_rules()
    benchmarks     = rules.get("financial_health_benchmarks", {})
    budget_rules   = get_budget_rules()
    mistakes       = get_common_mistakes()

    monthly_income   = profile.get("monthly_income", 0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    age              = profile.get("age", 30)
    goals            = profile.get("financial_goals", [])
    employment       = profile.get("employment_type", "salaried")

    # ── Budget Split (50/30/20) ───────────────────────────────────────────
    needs_target       = monthly_income * 0.50
    wants_target       = monthly_income * 0.20
    savings_target     = monthly_income * 0.30

    context = f"""
=== USER FINANCIAL DATA ===
Age                  : {age}
Employment           : {employment}
Monthly Income       : {rs(monthly_income)}
Monthly Expenses     : {rs(monthly_expenses)}
Existing Savings     : {rs(profile.get('existing_savings', 0))}
Existing Investments : {rs(profile.get('existing_investments', 0))}
Existing Debts       : {rs(profile.get('existing_debts', 0))}
Credit Score         : {profile.get('credit_score', 'unknown')}
Risk Tolerance       : {profile.get('risk_tolerance', 'moderate')}
Financial Goals      : {goals}

=== PRE-CALCULATED HEALTH METRICS ===
Monthly Surplus      : {rs(metrics['monthly_surplus'])}
Savings Rate         : {metrics['savings_rate']:.1f}%
Emergency Fund       : {metrics['emergency_months']:.1f} months
EMIs vs Income       : {('unknown (EMI not declared)' if metrics['dti_ratio'] is None else format(metrics['dti_ratio'], '.1f') + '%')}
Debt Still Owed      : {metrics.get('debt_balance_ratio', 0):.1f}% of a year's income (context only, not the EMI test)
Invested So Far      : {metrics['investment_rate']:.1f}% of a year's income
Preliminary Score    : {metrics['overall_score']}/100
Grade                : {metrics['grade']}

=== COMPONENT SCORES (use these as base) ===
Savings Rate Score   : {metrics['component_scores']['savings_rate']}/25
Emergency Fund Score : {metrics['component_scores']['emergency_fund']}/25
EMI Load Score       : {('unknown (excluded from score)' if metrics['component_scores']['debt_ratio'] is None else str(metrics['component_scores']['debt_ratio']) + '/25')}
Investments Score    : {metrics['component_scores']['investment_rate']}/15
Credit Score Score   : {('unknown (excluded from score)' if metrics['component_scores']['credit_score'] is None else str(metrics['component_scores']['credit_score']) + '/10')}

=== BENCHMARKS ===
Savings Rate         : Poor <10% | Average 10-19% | Good 20-29% | Excellent 30%+
Emergency Fund       : Poor <1 month | Average 1-3 | Good 3-6 | Excellent 6+ months
EMIs vs Income       : Excellent <20% | Good 20-35% | Average 36-49% | Poor 50%+
Invested So Far      : Poor <10% | Average 10-14% | Good 15-19% | Excellent 20%+ of a year's income
Credit Score         : Poor <650 | Average 650-699 | Good 700-749 | Excellent 750+

=== SUGGESTED BUDGET (50/20/30 India Rule) ===
Needs (50%)          : {rs(needs_target)}/month
Wants (20%)          : {rs(wants_target)}/month
Savings+Invest (30%) : {rs(savings_target)}/month

=== COMMON MISTAKES TO CHECK AGAINST ===
{json.dumps([m['mistake'] for m in mistakes[:5]], indent=2)}
"""
    return context


# ─── Summary Context Builder ──────────────────────────────────────────────────

def build_summary_context(
    profile: dict,
    health_result: dict,
    investment_result: dict,
    credit_result: dict,
    stock_result: dict
) -> str:
    """
    Build context for summary agent by combining
    outputs from all other agents.
    """
    monthly_income   = profile.get("monthly_income", 0)
    monthly_expenses = profile.get("monthly_expenses", 0)
    monthly_surplus  = monthly_income - monthly_expenses

    health_score = health_result.get("overall_score", 0)
    health_grade = health_result.get("grade", "N/A")

    top_card = ""
    if credit_result.get("recommendations"):
        top_card = credit_result["recommendations"][0].get("card_name", "")

    portfolio_alloc   = investment_result.get("portfolio_allocation", {})
    total_monthly_sip = investment_result.get("total_monthly_investment", 0)
    corpus_5yr        = investment_result.get("projected_corpus_5yr", 0)
    corpus_10yr       = investment_result.get("projected_corpus_10yr", 0)

    context = f"""
=== USER SUMMARY ===
Age              : {profile.get('age')}
Monthly Income   : {rs(monthly_income)}
Monthly Surplus  : {rs(monthly_surplus)}
Risk Tolerance   : {profile.get('risk_tolerance')}
Goals            : {profile.get('financial_goals', [])}

=== HEALTH AGENT OUTPUT ===
Overall Score    : {health_score}/100
Grade            : {health_grade}
Strengths        : {health_result.get('strengths', [])}
Improvement Areas: {[a.get('area', '') for a in health_result.get('improvement_areas', [])]}
Priority Actions : {health_result.get('priority_actions', [])}

=== INVESTMENT AGENT OUTPUT ===
Portfolio Alloc  : {json.dumps(portfolio_alloc)}
Total Monthly SIP: {rs(total_monthly_sip)}
5 Year Corpus    : {rs(corpus_5yr)}
10 Year Corpus   : {rs(corpus_10yr)}
Key Advice       : {investment_result.get('key_advice', '')}

=== CREDIT AGENT OUTPUT ===
Top Card         : {top_card}
Strategy Note    : {credit_result.get('strategy_note', '')}
Avoid Pitfalls   : {credit_result.get('avoid_pitfalls', [])}

=== STOCK AGENT OUTPUT ===
Strategy         : {stock_result.get('portfolio_strategy', '')}
SIP vs Lumpsum   : {stock_result.get('sip_vs_lumpsum', '')}

=== INSTRUCTIONS FOR SUMMARY ===
Synthesize all the above into a clear executive summary.
Be specific with rupee amounts.
Give top 3 priority actions the user should take immediately.
Be encouraging but honest.
All amounts in Indian Rupees.
"""
    return context
