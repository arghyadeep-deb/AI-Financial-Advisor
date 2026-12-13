"""Shared publication constraints. These explain cashflow.v1; they do not allocate money."""
from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Optional

from engines.cashflow import build_snapshot


@dataclass(frozen=True)
class ContributionEligibility:
    available_paise: Optional[int]
    reason: str

    @property
    def eligible(self):
        return self.available_paise is not None and self.available_paise > 0


def contribution_eligibility(*, snapshot=None, profile=None):
    """One check for agent fallbacks, all report sections and chat validation.

    A canonical supplied capacity wins; its explicit null never falls back to
    income minus expenses. Direct legacy callers use the same cashflow rules.
    """
    if snapshot is not None:
        return ContributionEligibility(snapshot.available_contribution_paise, snapshot.contribution_reason)
    profile = profile or {}
    if "available_monthly_contribution" in profile:
        value = profile["available_monthly_contribution"]
        amount = None if value is None else max(0, int(Decimal(str(value)) * 100))
        reason = profile.get("contribution_reason") or (
            "Investment capacity is unavailable; confirm the missing financial inputs first."
            if amount is None else
            "After obligations and emergency-fund top-up nothing remains to invest this month."
            if amount == 0 else "Estimated contribution from the canonical cash-flow snapshot.")
        return ContributionEligibility(amount, reason)
    snapshot = snapshot_from_profile(profile)
    if snapshot is None:
        return ContributionEligibility(None, "Investment capacity is unavailable; confirm the missing financial inputs first.")
    return contribution_eligibility(snapshot=snapshot)


def saved_contribution_eligibility(snapshot):
    """Read a stored capacity without deriving missing historical facts."""
    data = snapshot if isinstance(snapshot, dict) else {}
    value = data.get("available_contribution_paise")
    # Only canonical integer minor units authorize publication. Legacy missing,
    # malformed or null capacities are unavailable, never inferred from surplus.
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        value = None
    reason = ("Investment capacity is unavailable; confirm the missing financial inputs first."
              if value is None else
              "After obligations and emergency-fund top-up nothing remains to invest this month."
              if value == 0 else "Estimated contribution from the stored cash-flow snapshot.")
    return ContributionEligibility(value, reason)


def snapshot_from_profile(profile):
    """Adapt legacy exact rupee inputs once; never invent required balances."""
    fields = {"income_paise": "monthly_income", "expenses_paise": "monthly_expenses",
              "savings_paise": "existing_savings", "investments_paise": "existing_investments",
              "debt_balance_paise": "existing_debts", "monthly_debt_payment_paise": "monthly_debt_payment"}
    if any(profile.get(key) is None for key in ("monthly_income", "monthly_expenses", "existing_savings", "existing_debts")):
        return None
    values = {key: None if profile.get(field) is None else int(Decimal(str(profile[field])) * 100)
              for key, field in fields.items()}
    values["credit_score"] = profile.get("credit_score")
    snapshot = build_snapshot(values)
    if "available_monthly_contribution" in profile:
        eligibility = contribution_eligibility(profile=profile)
        snapshot.available_contribution_paise = eligibility.available_paise
        snapshot.contribution_reason = eligibility.reason
        snapshot.contribution_status = "unavailable" if eligibility.available_paise is None else "available" if eligibility.eligible else "none"
    return snapshot


_INVESTMENT = re.compile(r"\b(sips?|invest\w*|equity|gold|stocks?|funds?|portfolio|bonds?|contributions?)\b", re.I)
_ACTION_WORDS = (r"start\w*|begin\w*|buy\w*|invest(?:s|ing|ed)?|reinvest(?:s|ing|ed)?|increase\w*|allocat\w*|deploy\w*|put|"
                 r"contribut\w*|purchase\w*|open|set[ -]up|continu\w*|resum\w*|restart\w*|maintain\w*|"
                 r"renew\w*|keep|carry[ -]on|proceed\w*|go[ -]ahead|top[ -]?up|add|boost\w*|"
                 r"commit\w*|direct\w*|channel\w*|route\w*|schedul\w*|automat\w*|sustain\w*|retain\w*")
_ACTION = re.compile(r"\b(?:" + _ACTION_WORDS + r")\b", re.I)
_STEP_UP = re.compile(r"\bstep[ -]?up\b", re.I)
_NEGATIVE = re.compile(r"\b(?:do not|don't|cannot|can't|avoid|defer|pause)\s+(?:\w+\s+){0,2}(?:"
                       + _ACTION_WORDS + r")\b|\bnothing (?:left )?to invest\b|\bno (?:new |monthly )?(?:surplus|money|capacity|contribution) (?:left |available )?to invest\b", re.I)
_CONDITIONAL = re.compile(r"\b(?:before (?:any |new |further )*(?:start\w*|invest\w*|buy\w*|contribut\w*)|(?:once|after|until) .*(?:gap|shortfall|reserve|capacity|surplus).*(?:closed|funded|confirmed|positive|available))\b", re.I)
_TARGET = re.compile(r"\bretirement\s+(?:target|corpus)|\btarget\s+retirement\b", re.I)
_FUTURE_AMOUNT = re.compile(r"\b(?:build|reach|grow|have|worth|accumulate|project\w*)\b[^.!?\n]{0,80}(?:rs\.?|inr|₹)\s*[0-9][^.!?\n]{0,60}\b(?:years?|retirement|future)\b", re.I)
_FUTURE_FIRST = re.compile(r"\b(?:retirement|future|in\s+\d+\s+years?)\b[^.!?\n]{0,100}(?:rs\.?|inr|₹)\s*[0-9]", re.I)


def unsupported_projection(text):
    """Current public paths have no validated projection assumption pack."""
    return isinstance(text, str) and bool(_TARGET.search(text) or _FUTURE_AMOUNT.search(text)
                                         or _FUTURE_FIRST.search(text))


def incompatible_instruction(text, eligibility):
    if eligibility.eligible or not isinstance(text, str):
        return False
    # Sentence boundaries prevent a preceding negation from blessing a later order.
    for sentence in re.split(r"[.!?;\n]+|,\s*(?:but\s+)?|\bbut\b", text):
        # Only the negated/conditional action is excused, never an entire
        # sentence because it happens to contain 'once' or 'before'.
        actionable = _NEGATIVE.sub("", sentence)
        # Reserve funding is an obligation, not an investment instruction.
        actionable = re.sub(r"\b(?:emergency|reserve)[ -]fund\b", "reserve", actionable, flags=re.I)
        if _CONDITIONAL.search(actionable):
            continue
        if _STEP_UP.search(actionable) or (_INVESTMENT.search(actionable) and _ACTION.search(actionable)):
            return True
    return False


def constrain_narratives(value, eligibility):
    """Traverse every nested output, including unanticipated model tips/fields."""
    if isinstance(value, str):
        return eligibility.reason if incompatible_instruction(value, eligibility) else value
    if isinstance(value, dict):
        return {key: constrain_narratives(item, eligibility) for key, item in value.items()}
    if isinstance(value, list):
        return [constrain_narratives(item, eligibility) for item in value]
    return value


def projection_availability(profile):
    """No invented defaults or model-assigned assumption approval.

    No current public assumption pack is validated under D05. Even complete
    user inputs cannot open that independent gate.
    """
    required = ("retirement_age", "retirement_monthly_expenses", "inflation_rate",
                "withdrawal_rate", "projection_annual_return", "projection_assumption_version")
    missing = [field for field in required if profile.get(field) is None]
    return {"status": "unavailable" if missing else "gated", "missing_inputs": missing,
            "assumptions_version": profile.get("projection_assumption_version"),
            "rule_version": "projection-publication.v1", "assumption_status": "not_validated",
            "reason": ("Growth forecasts are turned off in this pilot. They need your retirement plans plus "
                       "checked assumptions for returns and inflation, which are not in place yet.")}


def withhold_unsupported_projections(value):
    """Remove numerical/narrative projection claims, including arbitrary model fields."""
    if isinstance(value, str):
        return "Projection unavailable; confirm inputs and validated assumptions." if unsupported_projection(value) else value
    if isinstance(value, dict):
        return {key: (None if re.search(r"corpus|retirement_target|target_amount|future_monthly_exp|future_annual_exp|^projected_|trajectory|^difference_\d+yr$", key, re.I)
                      else withhold_unsupported_projections(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [withhold_unsupported_projections(item) for item in value]
    return value


def unsupported_allocation_assets(allocation):
    """Reject a legacy universe without redistributing any excluded weight."""
    return sorted(key for key, value in allocation.items()
                  if key not in {"cash", "debt", "equity", "gold"}
                  and Decimal(str(value)) != 0)


def constrain_investment_output(result, profile, *, snapshot=None):
    eligibility = contribution_eligibility(snapshot=snapshot, profile=profile)
    allocation = result.get("portfolio_allocation") or {}
    unsupported = unsupported_allocation_assets(allocation)
    if unsupported:
        reason = "Allocation withheld: legacy asset classes are outside D05 scope; no replacement percentages have been assumed."
        result["allocation_status"] = {"status": "gated", "reason": reason,
                                       "unsupported_asset_classes": unsupported}
        eligibility = ContributionEligibility(None if eligibility.available_paise is None else 0, reason)
    elif not eligibility.eligible:
        result["allocation_status"] = {"status": "unavailable", "reason": eligibility.reason}
    elif "moderate" in {profile.get("risk_tolerance"), profile.get("chosen_risk_tolerance")}:
        # Owner decision for the pilot: exact percentages read as investment advice.
        reason = "No suggested split is shown for the moderate risk level in this pilot."
        result["allocation_status"] = {"status": "gated", "reason": reason}
        result.update(portfolio_allocation={}, monthly_sip_plan=[], stock_recommendations=[],
                      stock_strategy_note="", lumpsum_suggestions=[], key_advice=reason)
    else:
        result["portfolio_allocation"] = {key: value for key, value in allocation.items()
                                           if key in {"cash", "debt", "equity", "gold"}}
    result = withhold_unsupported_projections(constrain_narratives(result, eligibility))
    result["retirement"] = projection_availability(profile)
    result["projection"] = projection_availability(profile)
    for key in ("projected_corpus_5yr", "projected_corpus_10yr", "projected_corpus_20yr"):
        result[key] = None
    if not eligibility.eligible:
        unknown_total = ("total_monthly_investment" in result and result["total_monthly_investment"] is None)
        result.update(portfolio_allocation={}, monthly_sip_plan=[],
                      total_monthly_investment=None if eligibility.available_paise is None or unknown_total else 0, stock_recommendations=[],
                      stock_strategy_note="", lumpsum_suggestions=[], key_advice=eligibility.reason)
    return result
