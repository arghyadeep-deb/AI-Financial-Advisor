from typing import List, Optional
from decimal import Decimal, ROUND_FLOOR
from engines.advice import contribution_eligibility, unsupported_allocation_assets
from engines.product_limits import SECTION_80C_LIMIT, cap_monthly
from rag.kb_loader import (
    get_portfolio_allocation_by_age,
    get_risk_profile_allocation,
    load_systematic_rules
)


def apportion_rupees(total: int, weights: list) -> list[int]:
    """Largest remainders in input order; equal remainders favor earlier rows."""
    weights = [Decimal(str(w)) for w in weights]
    denominator = sum(weights)
    if total <= 0 or denominator <= 0:
        return [0] * len(weights)
    quotas = [Decimal(total) * w / denominator for w in weights]
    amounts = [int(q.to_integral_value(rounding=ROUND_FLOOR)) for q in quotas]
    order = sorted(range(len(weights)), key=lambda i: (-(quotas[i] - amounts[i]), i))
    for i in order[:total - sum(amounts)]:
        amounts[i] += 1
    return amounts


def _to_float(value) -> Optional[float]:
    """Convert allocation values to float when possible."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace("%", "")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


# ── Horizon, risk and tax-regime rules for the rules-based split ──────────
# Money needed within 3 years ("short") cannot ride out an equity fall, and
# lock-in products (ELSS 3 years, PPF 15 years, SGB 8 years) do not fit it.
SHORT_HORIZON_EQUITY_CAP = 10.0     # percent of the monthly amount
LOW_RISK_EQUITY_CAP = 20.0
LOW_RISK_GOLD_CAP = 10.0
SHORT_HORIZON_GOLD_CAP = 0.0


def _is_low(profile: dict) -> bool:
    # The declared choice wins when it is more cautious than the blended score.
    return "low" in {str(profile.get("risk_tolerance") or "").lower(),
                     str(profile.get("chosen_risk_tolerance") or "").lower()}


def plan_rules(profile: dict) -> dict:
    """Which products and caps the split may use for this profile.

    ``tax_regime`` is the lower regime from the saved Tax estimate ("new",
    "old", "same") or None when no estimate is saved.
    """
    horizon = str(profile.get("investment_horizon") or "long").lower().strip()
    short = horizon == "short"
    low = _is_low(profile)
    new_regime = str(profile.get("tax_regime") or "").lower() == "new"
    equity_cap = 100.0
    gold_cap = 100.0
    if low:
        equity_cap, gold_cap = min(equity_cap, LOW_RISK_EQUITY_CAP), min(gold_cap, LOW_RISK_GOLD_CAP)
    if short:
        equity_cap, gold_cap = min(equity_cap, SHORT_HORIZON_EQUITY_CAP), min(gold_cap, SHORT_HORIZON_GOLD_CAP)
    return {
        "short_horizon": short,
        "low_risk": low,
        "new_regime": new_regime,
        "equity_cap": equity_cap,
        "gold_cap": gold_cap,
        # Mid/small caps only with a long horizon and more than low risk.
        "midcap_allowed": horizon == "long" and not low,
        # ELSS: 3-year lock-in, often holds mid/small caps, and its only edge is
        # the old-regime 80C deduction.
        "elss_allowed": not short and not low and not new_regime,
        # PPF: 15-year lock-in.
        "ppf_allowed": not short,
    }


def plan_notes(profile: dict) -> list:
    """Plain sentences that explain the caps above; shown with the split."""
    rules = plan_rules(profile)
    notes = []
    if rules["short_horizon"]:
        notes.append(f"Your time horizon is under 3 years, so equity is capped at {SHORT_HORIZON_EQUITY_CAP:g}% "
                     "(large-cap index only) and the rest goes to liquid or short-term debt funds. "
                     "No mid-cap, small-cap, gold bonds or lock-in products such as ELSS or PPF.")
    elif rules["low_risk"]:
        notes.append(f"You chose low risk, so equity is capped at {LOW_RISK_EQUITY_CAP:g}% "
                     "(large-cap index only, no mid-cap or small-cap).")
    if rules["new_regime"]:
        saving = profile.get("tax_regime_saving_rupees")
        lower = f" by about Rs {int(saving):,} a year" if isinstance(saving, (int, float)) and saving > 0 else ""
        notes.append(f"Your saved tax estimate says the new regime is lower{lower}. The new regime gives no 80C "
                     "or 80CCD(1B) deduction, so this plan does not use ELSS, PPF or NPS to save tax.")
    return notes


def apply_plan_caps(allocation: dict, profile: dict) -> dict:
    """Cap equity and gold for short horizons and low risk; the excess goes to debt."""
    rules = plan_rules(profile)
    out = dict(allocation)
    moved = 0.0
    for key, cap in (("equity", rules["equity_cap"]), ("gold", rules["gold_cap"])):
        value = _to_float(out.get(key))
        if value is not None and value > cap:
            moved += value - cap
            out[key] = round(cap, 1)
    if moved:
        out["debt"] = round((_to_float(out.get("debt")) or 0.0) + moved, 1)
    return out


class InvestmentEngine:
    """
    Core investment calculation engine.

    Handles:
    - Portfolio allocation calculation
    - SIP future value projections
    - Retirement corpus calculations
    - Goal-based SIP requirements
    - Tax saving calculations
    """

    def __init__(self):
        self.rules = load_systematic_rules()

    # ─── Portfolio Allocation ─────────────────────────────────────────────

    def get_allocation(self, profile: dict) -> dict:
        """
        Get blended portfolio allocation.
        60% weight to age-based + 40% to risk-based.
        """
        age  = profile.get("age", 30)
        risk = profile.get("risk_tolerance", "moderate")

        age_alloc  = get_portfolio_allocation_by_age(age)
        risk_alloc = get_risk_profile_allocation(risk)

        all_keys = set(list(age_alloc.keys()) + list(risk_alloc.keys()))
        blended  = {}

        for key in all_keys:
            age_val = _to_float(age_alloc.get(key))
            risk_val = _to_float(risk_alloc.get(key))

            # Only blend numeric allocation buckets; skip metadata fields.
            if age_val is None and risk_val is None:
                continue

            age_num = age_val if age_val is not None else 0.0
            risk_num = risk_val if risk_val is not None else 0.0
            blended[key] = round((age_num * 0.6) + (risk_num * 0.4), 1)

        # Normalise to 100
        total = sum(blended.values())
        if total != 100 and total > 0:
            diff = 100 - total
            blended["equity"] = round(blended.get("equity", 0) + diff, 1)

        # Horizon and risk caps apply after the blend (short horizon / low risk).
        return apply_plan_caps(blended, profile)

    # ─── SIP Calculator ───────────────────────────────────────────────────

    def fv_sip(
        self,
        monthly:     float,
        annual_rate: float,
        years:       int
    ) -> int:
        """
        Future value of SIP.
        FV = P × [((1+r)^n - 1) / r] × (1+r)
        """
        if monthly <= 0 or years <= 0:
            return 0
        monthly = Decimal(str(monthly))
        r  = Decimal(str(annual_rate)) / 12 / 100
        n  = years * 12
        if r == 0:
            return round(monthly * n)
        fv = monthly * (((1 + r) ** n - 1) / r) * (1 + r)
        return round(fv)

    def fv_lumpsum(
        self,
        principal:   float,
        annual_rate: float,
        years:       int
    ) -> int:
        """
        Future value of lumpsum.
        FV = P × (1 + r)^n
        """
        if principal <= 0 or years <= 0:
            return 0
        return round(Decimal(str(principal)) * ((1 + Decimal(str(annual_rate)) / 100) ** years))

    def required_sip(
        self,
        target:      float,
        existing:    float,
        annual_rate: float,
        years:       int
    ) -> int:
        """
        Required monthly SIP to reach a target.
        Reverse of FV formula.
        """
        if years <= 0:
            return round(target)

        target, existing = Decimal(str(target)), Decimal(str(existing))
        r = Decimal(str(annual_rate)) / 12 / 100
        n = years * 12

        existing_fv      = self.fv_lumpsum(existing, annual_rate, years)
        remaining_target = max(0, target - existing_fv)

        if remaining_target <= 0:
            return 0

        if r == 0:
            return round(remaining_target / n)

        denominator = (((1 + r) ** n - 1) / r) * (1 + r)
        if denominator <= 0:
            return round(remaining_target)

        return round(remaining_target / denominator)

    # ─── Projections ──────────────────────────────────────────────────────

    def project_corpus(
        self,
        monthly:     float,
        annual_rate: float,
        existing:    float,
        years_list:  List[int]
    ) -> dict:
        """
        Project corpus at multiple time horizons.
        Returns dict keyed by years.
        """
        result = {}
        for years in years_list:
            sip_fv     = self.fv_sip(monthly, annual_rate, years)
            lumpsum_fv = self.fv_lumpsum(existing, annual_rate, years)
            result[years] = sip_fv + lumpsum_fv
        return result

    def project_both_trajectories(
        self,
        profile:          dict,
        current_monthly:  float,
        optimized_monthly: float,
        years_list:       List[int] = None
    ) -> dict:
        """
        Project corpus for current vs optimized trajectory.
        Current  → 8% annual return
        Optimized → 11% annual return
        """
        if years_list is None:
            age              = profile.get("age", 30)
            years_to_retire  = max(0, 60 - age)
            years_list       = [5, 10, 20, years_to_retire]

        existing = profile.get("existing_investments", 0)

        current   = self.project_corpus(current_monthly,   8,  existing, years_list)
        optimized = self.project_corpus(optimized_monthly, 11, existing, years_list)

        return {
            "current":   current,
            "optimized": optimized
        }

    # ─── SIP Plan Builder ─────────────────────────────────────────────────

    def build_sip_plan(self, profile: dict, allocation: dict) -> dict:
        """
        Build a complete SIP plan for the user.
        Returns SIP breakdown + total + tax saving plan.
        """
        monthly_income   = Decimal(str(profile.get("monthly_income", 0)))
        monthly_expenses = Decimal(str(profile.get("monthly_expenses", 0)))
        existing_savings = Decimal(str(profile.get("existing_savings", 0)))

        # ── Emergency Fund Check ──────────────────────────────────────────
        emergency_needed = monthly_expenses * 6
        emergency_gap    = max(0, emergency_needed - existing_savings)
        # Use cashflow.v1 for direct callers too, including debt payments and
        # reserve funding. Keep the established whole-rupee SIP boundary.
        eligibility = contribution_eligibility(profile=profile)
        investable = (eligibility.available_paise or 0) // 100
        # The legacy SIP formatter has no cash row. Refuse an unsupported
        # universe or nonzero cash weight rather than renormalizing its shares.
        allocation_blocked = bool(unsupported_allocation_assets(allocation)) or Decimal(str(allocation.get("cash", 0))) != 0
        if allocation_blocked:
            investable = 0

        equity_sip, debt_sip, gold_sip = apportion_rupees(investable, [
            allocation.get("equity", 60), allocation.get("debt", 30), allocation.get("gold", 10)])

        sip_plan = []
        tax_plan = {
            "section_80C":       {"instrument": "", "amount": 0, "remaining_limit": 150000},
            "section_80CCD_1B":  {"instrument": "NPS Tier 1", "amount": 0, "tax_saved": 0},
            "section_80D":       {"instrument": "Health Insurance", "amount": 25000},
            "total_tax_saved_annually": 0
        }

        # ── Tax bracket ───────────────────────────────────────────────────
        tax_bracket = Decimal("0.30") if monthly_income > 100000 else Decimal("0.20") if monthly_income > 50000 else Decimal("0.05")
        running_80c = 0

        rules = plan_rules(profile)

        # ── Equity SIP ────────────────────────────────────────────────────
        if equity_sip > 0:
            weights = [35 if rules["elss_allowed"] else 0, 40, 25 if rules["midcap_allowed"] else 0]
            elss_amt, nifty_amt, midcap_amt = apportion_rupees(equity_sip, weights)
            # ELSS has no deposit cap; the 80C deduction share is kept to the PPF-equivalent monthly amount.
            overflow = max(0, elss_amt - SECTION_80C_LIMIT // 12)
            elss_amt -= overflow
            extra_nifty, extra_midcap = apportion_rupees(overflow, weights[1:])
            nifty_amt += extra_nifty
            midcap_amt += extra_midcap

            if elss_amt > 0:
                sip_plan.append({
                    "instrument":      "ELSS Fund (Direct plan)",
                    "category":        "Equity — Tax Saving",
                    "monthly_amount":  elss_amt,
                    "rationale":       "80C deduction under the old tax regime only, with equity returns. 3 year lock-in.",
                    "expected_return": "10-12% per annum"
                })
                running_80c += elss_amt * 12

            sip_plan.append({
                "instrument":      "Nifty 50 Index Fund (Direct plan)",
                "category":        "Equity — Large Cap Index",
                "monthly_amount":  nifty_amt,
                "rationale":       ("Small large-cap share only: money needed within 3 years should not depend on the market."
                                    if rules["short_horizon"] else
                                    "Core equity holding. Low cost. Market returns."),
                "expected_return": "11-13% per annum"
            })

            if midcap_amt > 0:
                sip_plan.append({
                    "instrument":      "Nifty Midcap 150 Index Fund",
                    "category":        "Equity — Mid Cap",
                    "monthly_amount":  midcap_amt,
                    "rationale":       "Higher growth potential for long term.",
                    "expected_return": "12-15% per annum"
                })

        # ── Debt SIP ──────────────────────────────────────────────────────
        if debt_sip > 0:
            ppf_amt, liquid_amt = apportion_rupees(debt_sip, [60 if rules["ppf_allowed"] else 0, 40])
            ppf_amt, overflow = cap_monthly("ppf", ppf_amt)   # PPF: Rs 1,50,000 a year (engines/product_limits.py)
            liquid_amt += overflow

            if ppf_amt > 0:
                sip_plan.append({
                    "instrument":      "PPF — Public Provident Fund",
                    "category":        "Fixed Income — Government",
                    "monthly_amount":  ppf_amt,
                    "rationale":       ("Government-backed long-term saving with tax-free interest; 15-year lock-in. "
                                        "Under the new regime it gives no 80C deduction."
                                        if rules["new_regime"] else
                                        "EEE tax treatment (80C deduction only under the old regime). Government-backed; "
                                        "the government sets the rate each quarter (7.1% here). 15-year lock-in."),
                    "expected_return": "7.1% tax free"
                })
                if not rules["new_regime"]:
                    running_80c += ppf_amt * 12

            if liquid_amt > 0:
                sip_plan.append({
                    "instrument":      "Liquid Fund (Direct plan)",
                    "category":        "Fixed Income — Liquid",
                    "monthly_amount":  liquid_amt,
                    "rationale":       ("No lock-in and low volatility, for money you may need within 3 years."
                                        if rules["short_horizon"] else "Better than FD for short term parking."),
                    "expected_return": "6.5-7% per annum"
                })

        # Mixed-asset NPS requires a separate evidenced split; no extra budget.
        if gold_sip > 0:
            sip_plan.append({
                "instrument":      "Sovereign Gold Bonds (SGB)",
                "category":        "Gold",
                "monthly_amount":  gold_sip,
                "rationale":       "2.5% interest + gold appreciation + tax free at maturity.",
                "expected_return": "Gold price + 2.5% per annum"
            })

        # ── Tax Plan ──────────────────────────────────────────────────────
        running_80c  = 0 if rules["new_regime"] else min(running_80c, SECTION_80C_LIMIT)
        tax_plan["section_80C"]["instrument"]      = "" if rules["new_regime"] else "ELSS + PPF"
        if rules["new_regime"]:
            tax_plan["regime_note"] = "New regime: no 80C, 80CCD(1B) or 80D deduction."
        tax_plan["section_80C"]["amount"]          = round(running_80c)
        tax_plan["section_80C"]["remaining_limit"] = max(0, SECTION_80C_LIMIT - round(running_80c))

        tax_saved_80c   = round(running_80c * tax_bracket)
        tax_saved_nps   = tax_plan["section_80CCD_1B"]["tax_saved"]
        tax_saved_80d   = 0 if rules["new_regime"] else round(25000 * tax_bracket)

        tax_plan["total_tax_saved_annually"] = tax_saved_80c + tax_saved_nps + tax_saved_80d

        total_sip = sum(s["monthly_amount"] for s in sip_plan)

        # Every class has already conserved its budget, including capped rows.
        sip_plan = [s for s in sip_plan if s["monthly_amount"] > 0]

        return {
            "sip_plan":      sip_plan,
            "allocation_status": "gated" if allocation_blocked else "illustrative",
            "rounding_note": "Largest remainders in whole rupees, first by class then fund; ties use row order. Class error is less than Rs 1. Mixed-asset NPS is excluded. Illustrative amounts; instrument minimums need separate verification.",
            "total_sip":     None if eligibility.available_paise is None else total_sip,
            "tax_plan":      tax_plan,
            "emergency_gap": round(emergency_gap),
            "investable":    None if eligibility.available_paise is None else investable,
            "plan_notes":    plan_notes(profile),
        }

    # ─── Retirement Calculator ────────────────────────────────────────────

    def retirement_corpus_needed(
        self,
        monthly_expenses: float,
        current_age:      int,
        retirement_age:   int  = 60,
        inflation_rate:   float = 6.0,
        withdrawal_rate:  float = 4.0
    ) -> dict:
        """
        Calculate how much corpus is needed at retirement.

        Uses:
        - Inflation-adjusted future expenses
        - 4% safe withdrawal rate
        """
        years_to_retire    = max(0, retirement_age - current_age)

        # Future monthly expenses adjusted for inflation
        future_monthly     = Decimal(str(monthly_expenses)) * ((1 + Decimal(str(inflation_rate)) / 100) ** years_to_retire)
        future_annual      = future_monthly * 12

        # Corpus needed at 4% withdrawal rate
        corpus_needed      = future_annual / (Decimal(str(withdrawal_rate)) / 100)

        return {
            "years_to_retire":    years_to_retire,
            "future_monthly_exp": round(future_monthly),
            "future_annual_exp":  round(future_annual),
            "corpus_needed":      round(corpus_needed),
            "withdrawal_rate":    withdrawal_rate
        }
