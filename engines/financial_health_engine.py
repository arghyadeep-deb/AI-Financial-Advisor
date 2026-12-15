from backend.core.money import rs
from typing import Optional
from rag.kb_loader import get_health_benchmarks, get_budget_rules
from engines.credit_bands import GOOD_FROM, band_for


class FinancialHealthEngine:
    """
    Calculates financial health scores and metrics.

    Used by health_agent as the calculation backbone.
    All scoring logic lives here — not in the agent.

    Scoring Components:
    - Savings Rate     (25 points)
    - Emergency Fund   (25 points)
    - Debt Ratio       (25 points)
    - Investment Rate  (15 points)
    - Credit Score     (10 points)
    Total              100 points
    """

    def __init__(self):
        self.benchmarks = get_health_benchmarks()
        self.weights    = self.benchmarks.get("health_score_weights", {
            "savings_rate":    25,
            "emergency_fund":  25,
            "debt_to_income":  25,
            "investment_rate": 15,
            "credit_score":    10
        })

    # ─── Master Calculate Method ──────────────────────────────────────────

    def calculate(self, profile: dict) -> dict:
        """
        Run full financial health calculation.
        Returns complete health report dict.
        """

        monthly_income   = profile.get("monthly_income",       1)
        monthly_expenses = profile.get("monthly_expenses",      0)
        existing_savings = profile.get("existing_savings",      0)
        existing_invest  = profile.get("existing_investments",  0)
        existing_debts   = profile.get("existing_debts",        0) or 0
        # Loan EMIs are declared apart from everyday expenses (see engines/cashflow.py).
        # None == not declared: with a debt balance the EMI load is then unknown, never guessed.
        debt_payment     = profile.get("monthly_debt_payment")
        if debt_payment is None and existing_debts <= 0:
            debt_payment = 0
        credit_score     = profile.get("credit_score")        # None == unknown (never defaulted)
        age              = profile.get("age",                   30)

        # ── Core Metrics ──────────────────────────────────────────────────
        monthly_surplus  = monthly_income - monthly_expenses
        savings_rate     = self._savings_rate(monthly_income, monthly_expenses + (debt_payment or 0))
        emergency_months = self._emergency_months(existing_savings, monthly_expenses)
        dti_ratio        = self._dti_ratio(debt_payment, monthly_income)       # None == unknown
        debt_balance_ratio = self._debt_balance_ratio(existing_debts, monthly_income)
        investment_rate  = self._investment_rate(existing_invest, monthly_income)

        # ── Component Scores ──────────────────────────────────────────────
        savings_score    = self._score_savings_rate(savings_rate)
        emergency_score  = self._score_emergency_fund(emergency_months)
        debt_score       = self._score_debt_ratio(dti_ratio) if dti_ratio is not None else None
        invest_score     = self._score_investment_rate(investment_rate)
        credit_comp      = (self._score_credit_score(credit_score)
                            if credit_score is not None else None)

        # Unknown inputs are excluded, not guessed: the score is points earned
        # over the points that can be assessed, and the basis is reported.
        points           = savings_score + emergency_score + (debt_score or 0) + invest_score + (credit_comp or 0)
        available_points = 100 - (10 if credit_comp is None else 0) - (25 if debt_score is None else 0)
        excluded         = ([] if debt_score is not None else ["debt_ratio"]) + \
                           ([] if credit_comp is not None else ["credit_score"])
        overall_score    = points / available_points * 100

        grade            = self._get_grade(overall_score)

        # ── Budget Suggestion ─────────────────────────────────────────────
        budget           = self._budget_suggestion(monthly_income)

        # ── Emergency Fund Gap ────────────────────────────────────────────
        emergency_needed = monthly_expenses * 6
        emergency_gap    = max(0, emergency_needed - existing_savings)

        return {
            "overall_score":   round(overall_score, 1),
            "grade":           grade,
            "score_basis": {
                "points":           points,
                "available_points": available_points,
                "excluded":         excluded,
                "partial":          bool(excluded),
            },

            "raw_metrics": {
                "monthly_surplus":   round(monthly_surplus,  2),
                "monthly_shortfall": round(max(0, -monthly_surplus), 2),
                "savings_rate":      round(savings_rate,     2),
                "emergency_months":  round(emergency_months, 2),
                "dti_ratio":         round(dti_ratio, 2) if dti_ratio is not None else None,
                "debt_balance_ratio": round(debt_balance_ratio, 2),
                "monthly_debt_payment": debt_payment,
                "investment_rate":   round(investment_rate,  2),
                "emergency_gap":     round(emergency_gap,    2),
                "emergency_needed":  round(emergency_needed, 2)
            },

            "component_scores": {
                "savings_rate":    savings_score,
                "emergency_fund":  emergency_score,
                "debt_ratio":      debt_score,
                "investment_rate": invest_score,
                "credit_score":    credit_comp
            },

            "components": {
                "savings_rate": {
                    "score":     savings_score,
                    "max":       25,
                    "value":     f"{savings_rate:.1f}%",
                    "benchmark": "30%+ of income left after expenses and EMIs for full points (20%+ is good)",
                    "status":    "good" if savings_rate >= 20 else "needs_work"
                },
                "emergency_fund": {
                    "score":     emergency_score,
                    "max":       25,
                    "value":     f"{emergency_months:.1f} months",
                    "benchmark": "6 months of expenses for full points",
                    "status":    "good" if emergency_months >= 6 else "needs_work"
                },
                "debt_ratio": {
                    "score":     debt_score,
                    "max":       25,
                    "value":     (f"{dti_ratio:.1f}% of income goes to EMIs" if dti_ratio is not None
                                  else "unknown (add your monthly EMI)"),
                    "benchmark": "EMIs below 20% of income for full points (below 36% is fine)",
                    "status":    ("unknown" if dti_ratio is None
                                  else "good" if dti_ratio < 36 else "needs_work")
                },
                "investment_rate": {
                    "score":     invest_score,
                    "max":       15,
                    "value":     f"{investment_rate:.1f}% of a year's income"
                                 + (" (from your saved holdings on Portfolio)"
                                    if profile.get("investments_source") == "saved_holdings" else ""),
                    "benchmark": "20%+ of a year's income invested so far for full points",
                    "status":    "good" if investment_rate >= 15 else "needs_work"
                },
                "credit_score": {
                    "score":     credit_comp,
                    "max":       10,
                    "value":     str(credit_score) if credit_score is not None else "unknown",
                    "benchmark": "800+ for full points (750+ is good)",
                    # Same cut-off as the "Good" band the Credit page and the chat use (engines/credit_bands.py).
                    "status":    ("unknown" if credit_score is None
                                  else "good" if credit_score >= GOOD_FROM else "needs_work"),
                    "band":      (band_for(credit_score) or {}).get("label"),
                    "band_range": (band_for(credit_score) or {}).get("range"),
                }
            },

            "budget_suggestion": budget
        }

    # ─── Metric Calculators ───────────────────────────────────────────────

    def _savings_rate(
        self,
        monthly_income:   float,
        monthly_expenses: float
    ) -> float:
        """Monthly savings as % of income."""
        if monthly_income <= 0:
            return 0.0
        return max(0, (monthly_income - monthly_expenses) / monthly_income * 100)

    def _emergency_months(
        self,
        existing_savings: float,
        monthly_expenses: float
    ) -> float:
        """How many months of expenses are covered by savings."""
        if monthly_expenses <= 0:
            return 0.0
        return existing_savings / monthly_expenses

    def _dti_ratio(
        self,
        monthly_debt_payment: Optional[float],
        monthly_income:       float
    ):
        """Monthly EMIs as % of monthly income (the debt-to-income / FOIR test lenders use).

        None when the EMI is not declared. The debt balance is not a monthly burden and is
        never compared with this benchmark (a home loan balance can be several years' income).
        """
        if monthly_debt_payment is None:
            return None
        if monthly_income <= 0:
            return 0.0
        return monthly_debt_payment / monthly_income * 100

    def _debt_balance_ratio(
        self,
        existing_debts: float,
        monthly_income: float
    ) -> float:
        """Debt still owed as % of a year's income. Context only; not scored."""
        if monthly_income <= 0:
            return 0.0
        return existing_debts / (monthly_income * 12) * 100

    def _investment_rate(
        self,
        existing_investments: float,
        monthly_income:       float
    ) -> float:
        """Investments built up so far as % of a year's income.

        The profile records what is invested today, not a monthly SIP, so this is a
        stock measure and is labelled as one (no guessed holding period).
        """
        if monthly_income <= 0:
            return 0.0
        return existing_investments / (monthly_income * 12) * 100

    # ─── Score Calculators ────────────────────────────────────────────────

    def _score_savings_rate(self, rate: float) -> int:
        """
        Savings Rate → Score (max 25)
        30%+ = 25 | 20-29% = 20 | 10-19% = 12 | <10% = 5
        """
        if rate >= 30:   return 25
        if rate >= 20:   return 20
        if rate >= 10:   return 12
        return 5

    def _score_emergency_fund(self, months: float) -> int:
        """
        Emergency Fund → Score (max 25)
        6+ = 25 | 3-6 = 15 | 1-3 = 8 | <1 = 0
        """
        if months >= 6:  return 25
        if months >= 3:  return 15
        if months >= 1:  return 8
        return 0

    def _score_debt_ratio(self, dti: float) -> int:
        """
        EMI-to-income → Score (max 25)
        <20% = 25 | 20-35% = 18 | 36-49% = 10 | 50%+ = 3
        """
        if dti < 20:     return 25
        if dti < 36:     return 18
        if dti < 50:     return 10
        return 3

    def _score_investment_rate(self, rate: float) -> int:
        """
        Investment Rate → Score (max 15)
        20%+ = 15 | 15-19% = 12 | 10-14% = 8 | <10% = 3
        """
        if rate >= 20:   return 15
        if rate >= 15:   return 12
        if rate >= 10:   return 8
        return 3

    @staticmethod
    def _score_credit_score(score: int) -> int:
        """
        Credit Score → Score (max 10)
        800+ = 10 | 750-799 = 8 | 700-749 = 6 | 650-699 = 4 | <650 = 2
        """
        if score >= 800: return 10
        if score >= 750: return 8
        if score >= 700: return 6
        if score >= 650: return 4
        return 2

    # ─── Grade ────────────────────────────────────────────────────────────

    def _get_grade(self, score: float) -> str:
        """Convert numeric score to letter grade."""
        if score >= 90:  return "A+"
        if score >= 80:  return "A"
        if score >= 70:  return "B+"
        if score >= 60:  return "B"
        if score >= 50:  return "C"
        return "D"

    # ─── Budget Suggestion ────────────────────────────────────────────────

    def _budget_suggestion(self, monthly_income: float) -> dict:
        """50/20/30 India adapted budget split."""
        return {
            "needs":               round(monthly_income * 0.50),
            "wants":               round(monthly_income * 0.20),
            "savings_investments": round(monthly_income * 0.30),
            "note":                "50% needs | 20% wants | 30% savings and investments"
        }

    # ─── Improvement Suggestions ──────────────────────────────────────────

    def get_improvement_suggestions(self, profile: dict) -> list:
        """
        Generate specific improvement suggestions
        based on the calculated metrics.
        """
        result = self.calculate(profile)
        metrics = result["raw_metrics"]
        suggestions = []

        monthly_income   = profile.get("monthly_income", 0)
        monthly_expenses = profile.get("monthly_expenses", 0)
        shortfall        = metrics.get("monthly_shortfall", 0)
        # Canonical affordable amount supplied by the analysis service; the
        # sentinel means "not supplied" (direct engine callers / unit tests).
        available        = profile.get("available_monthly_contribution", "unset")

        if shortfall > 0:
            suggestions.append({
                "area":     "Monthly Deficit",
                "current":  f"Expenses exceed income by {rs(shortfall)}",
                "target":   "Income at or above expenses",
                "action_steps": [
                    f"Close the monthly gap of {rs(shortfall)} by reducing spending or raising income",
                    "Review recurring subscriptions and large discretionary categories first",
                    "Do not start new investments until the monthly gap is closed",
                ]
            })

        # ── Emergency Fund ────────────────────────────────────────────────
        if metrics["emergency_months"] < 6 and shortfall <= 0:
            gap     = metrics["emergency_gap"]
            # Never more than is left after expenses and EMIs.
            room    = max(0, monthly_income - monthly_expenses - (profile.get("monthly_debt_payment") or 0))
            monthly = min(-(-gap // 12), room)
            suggestions.append({
                "area":     "Emergency Fund",
                "current":  f"{metrics['emergency_months']:.1f} months",
                "target":   "6 months",
                "action_steps": [
                    (f"Save {rs(monthly)}/month in an easy-access savings account" if monthly > 0 else
                     "Once money is left after expenses and EMIs, keep it in an easy-access savings account"),
                    f"Target: {rs(gap)} total to reach 6 months",
                    "Keep emergency money separate from everyday spending"
                ]
            })

        # ── Savings Rate ──────────────────────────────────────────────────
        if metrics["savings_rate"] < 20 and shortfall <= 0:
            target_saving  = round(monthly_income * 0.20)
            current_saving = round(monthly_income - monthly_expenses - (metrics.get("monthly_debt_payment") or 0))
            gap            = max(0, target_saving - current_saving)
            suggestions.append({
                "area":     "Savings Rate",
                "current":  f"{metrics['savings_rate']:.1f}% of income",
                "target":   "20%+ of income",
                "action_steps": [
                    f"Increase monthly savings by {rs(gap)}",
                    "Review subscriptions and discretionary spending",
                    "Set up auto-transfer on salary credit date"
                ]
            })

        # ── Investment Rate ───────────────────────────────────────────────
        can_invest = available == "unset" and shortfall <= 0 or (available != "unset" and bool(available))
        if metrics["investment_rate"] < 15 and can_invest:
            suggestions.append({
                "area":     "Investments",
                "current":  f"{metrics['investment_rate']:.1f}% of a year's income",
                "target":   "20%+ of a year's income",
                "action_steps": ([
                    f"Invest {rs(int(available))} a month, the amount that is safe after your EMIs and the emergency-fund top-up"
                ] if available != "unset" and available and int(available) > 0 else []) + [
                    "Your investments so far are under 15% of a year's income; Portfolio shows what your monthly position supports",
                    "Investment products and tax treatment are not advised on this page"
                ]
            })

        # ── Debt Ratio ────────────────────────────────────────────────────
        if metrics["dti_ratio"] is not None and metrics["dti_ratio"] > 36:
            suggestions.append({
                "area":     "Debt Management",
                "current":  f"EMIs are {metrics['dti_ratio']:.1f}% of income",
                "target":   "Below 36% of income",
                "action_steps": [
                    "List all debts by interest rate",
                    "Pay highest interest debt first",
                    "Avoid new personal loans above 12% interest"
                ]
            })

        return suggestions[:3]