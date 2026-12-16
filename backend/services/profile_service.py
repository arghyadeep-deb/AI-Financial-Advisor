"""Profile persistence with exact money and revisions (T104 / FR-002, FR-003, F001-FR10, FR11).

* All money is stored as integer paise; the legacy float columns are written
  only here, derived from paise, so they can never diverge (rollback aid).
* Every material change creates an immutable ``ProfileRevision`` and bumps
  ``FinancialProfile.revision`` using a compare-and-swap UPDATE.
* ``to_agent_dict`` and ``snapshot_for`` are the ONLY ways other modules read
  profile money, so API, agents, chat and UI see the same facts.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import null, update
from sqlalchemy.orm import Session

from backend.core.money import paise_to_float, rupees_to_paise
from backend.models.models import FinancialProfile, ProfileRevision
from engines.cashflow import FinanceSnapshot, build_snapshot

# (request field, paise column)
MONEY_FIELDS: List[Tuple[str, str]] = [
    ("monthly_income",       "monthly_income_paise"),
    ("monthly_expenses",     "monthly_expenses_paise"),
    ("existing_savings",     "existing_savings_paise"),
    ("existing_investments", "existing_investments_paise"),
    ("existing_debts",       "existing_debts_paise"),
    ("monthly_credit_spend", "monthly_credit_spend_paise"),
]
DEBT_PAYMENT = ("monthly_debt_payment", "monthly_debt_payment_paise")
PLAIN_FIELDS = ["age", "employment_type", "risk_tolerance", "investment_horizon",
                "financial_goals", "top_spend_categories"]


class ProfileIncomplete(HTTPException):
    def __init__(self, fields: List[str]):
        super().__init__(
            status_code=422,
            detail={"code": "profile_incomplete",
                    "message": "Some profile values are unknown. Provide them before running this calculation.",
                    "fields": fields},
        )


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _paise(value) -> Optional[int]:
    return None if value is None else rupees_to_paise(value)


# Income and expenses drive every figure and are required.  The balances below
# are labelled optional in the UI: when the user left one blank it is treated as
# 0 for analysis and reported back in ``assumed_zero_inputs``.
REQUIRED_MONEY = ("monthly_income", "monthly_expenses")
OPTIONAL_BALANCES = ("existing_savings", "existing_investments", "existing_debts")

# Which results lean on each optional balance (shown to the user when a blank
# balance was counted as 0, so they know what to add for a fuller answer).
ASSUMED_ZERO_EFFECTS: Dict[str, str] = {
    "existing_savings": "Emergency-fund gap and the monthly reserve top-up assume no savings.",
    "existing_investments": "Net worth and current-portfolio checks assume no existing investments.",
    "existing_debts": "Debt ratios and debt-payoff advice assume no outstanding debt.",
}


def _legacy_unverified(profile: FinancialProfile, field: str, col: str) -> bool:
    """A migrated row whose legacy float could not be converted exactly: the
    user DID give a value, we just cannot trust it, so it must be re-entered
    instead of becoming 0.  A field the user left blank has no legacy float."""
    return getattr(profile, col) is None and getattr(profile, field, None) is not None


def needs_reentry(profile: FinancialProfile) -> List[str]:
    """Inputs that must be (re-)entered before analysis can run.

    Required income/expenses when unknown, and any optional balance whose
    legacy value could not be verified.  A blank optional balance (never
    supplied) does not block analysis; see ``assumed_zero_inputs``.
    Credit spending is optional and never blocks cash-flow calculations.
    """
    return [field for field, col in MONEY_FIELDS
            if field != "monthly_credit_spend" and getattr(profile, col) is None
            and (field in REQUIRED_MONEY or _legacy_unverified(profile, field, col))]


def assumed_zero_inputs(profile: FinancialProfile,
                        overrides: Optional[Dict[str, Any]] = None) -> List[str]:
    """Optional balances that are blank and will be counted as 0 for analysis."""
    ov = overrides or {}
    out = []
    for field, col in MONEY_FIELDS:
        if field not in OPTIONAL_BALANCES:
            continue
        if field in ov:
            if ov[field] is None:
                out.append(field)
        elif getattr(profile, col) is None and not _legacy_unverified(profile, field, col):
            out.append(field)
    return out


def input_notes(fields: List[str]) -> List[Dict[str, str]]:
    return [{"field": f, "assumed": "0", "effect": ASSUMED_ZERO_EFFECTS[f]} for f in fields]


def revision_snapshot(profile: FinancialProfile) -> Dict[str, Any]:
    """Immutable record of the inputs at this revision (no floats)."""
    data: Dict[str, Any] = {col: getattr(profile, col) for _, col in MONEY_FIELDS}
    data[DEBT_PAYMENT[1]] = getattr(profile, DEBT_PAYMENT[1])
    for f in PLAIN_FIELDS:
        data[f] = getattr(profile, f)
    data["credit_score"] = profile.credit_score
    return data


class ProfileService:

    def __init__(self, db: Session):
        self.db = db

    # ── write ─────────────────────────────────────────────────────────────
    def save(self, user_id: int, data: Dict[str, Any]) -> FinancialProfile:
        """Create or update the saved profile.  ``data`` comes from the
        validated request (Decimal rupees).  Returns the stored row."""
        expected = data.pop("expected_revision", None)
        paise_values: Dict[str, Optional[int]] = {col: _paise(data.get(f)) for f, col in MONEY_FIELDS}
        paise_values[DEBT_PAYMENT[1]] = _paise(data.get(DEBT_PAYMENT[0]))
        plain = {f: data.get(f) for f in PLAIN_FIELDS}
        plain["financial_goals"] = list(plain.get("financial_goals") or [])
        plain["top_spend_categories"] = list(plain.get("top_spend_categories") or [])
        credit = data.get("credit_score")
        legacy = self._legacy_floats(paise_values)

        profile = self.db.query(FinancialProfile).filter(FinancialProfile.user_id == user_id).first()
        now = _now()

        if profile is None:
            profile = FinancialProfile(
                user_id=user_id, revision=1, schema_version=1,
                credit_score=credit, credit_score_source="user" if credit is not None else None,
                **plain, **paise_values,
                **{field: null() if value is None else value for field, value in legacy.items()})
            self.db.add(profile)
            self.db.flush()
            self.db.add(ProfileRevision(user_id=user_id, revision=1, source="user_edit",
                                        snapshot=revision_snapshot(profile), created_at=now))
            self.db.commit()
            self.db.refresh(profile)
            return profile

        if expected is not None and expected != profile.revision:
            raise HTTPException(409, detail={"code": "revision_conflict",
                                             "message": "The profile changed since you loaded it.",
                                             "current_revision": profile.revision})

        before = revision_snapshot(profile)
        candidate = {**paise_values, **plain, "credit_score": credit}
        if all(before.get(k) == v for k, v in candidate.items()):
            return profile                      # nothing changed: no new revision

        old_rev = profile.revision
        values = dict(candidate)
        values.pop("credit_score")
        res = self.db.execute(
            update(FinancialProfile)
            .where(FinancialProfile.id == profile.id, FinancialProfile.revision == old_rev)
            .values(**values, **legacy, credit_score=credit,
                    credit_score_source=("user" if credit is not None else None),
                    revision=old_rev + 1, updated_at=now))
        if res.rowcount != 1:
            self.db.rollback()
            raise HTTPException(409, detail={"code": "revision_conflict",
                                             "message": "The profile was modified concurrently; reload and retry."})
        self.db.expire(profile)
        profile = self.db.get(FinancialProfile, profile.id)
        self.db.add(ProfileRevision(user_id=user_id, revision=old_rev + 1, source="user_edit",
                                    snapshot=revision_snapshot(profile), created_at=now))
        self.db.commit()
        self.db.refresh(profile)
        return profile

    @staticmethod
    def _legacy_floats(paise_values: Dict[str, Optional[int]]) -> Dict[str, Optional[float]]:
        return {f: paise_to_float(paise_values[col]) for f, col in MONEY_FIELDS}

    # ── read ──────────────────────────────────────────────────────────────
    def get(self, user_id: int) -> Optional[FinancialProfile]:
        return self.db.query(FinancialProfile).filter(FinancialProfile.user_id == user_id).first()

    def get_or_raise(self, user_id: int) -> FinancialProfile:
        profile = self.get(user_id)
        if not profile:
            raise HTTPException(status_code=404,
                                detail="Profile not found. Please complete your profile first.")
        return profile


# ── canonical views (used by analysis, chat, UI) ───────────────────────────

def profile_money(profile: FinancialProfile,
                  overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Paise-valued mapping for ``build_snapshot`` with optional scenario overrides
    (Decimal rupees).  Raises ProfileIncomplete when required money is unknown."""
    ov = overrides or {}
    def pick(field: str, col: str):
        if field in ov:
            return _paise(ov[field])
        return getattr(profile, col)

    income = pick("monthly_income", "monthly_income_paise")
    expenses = pick("monthly_expenses", "monthly_expenses_paise")
    savings = pick("existing_savings", "existing_savings_paise")
    debts = pick("existing_debts", "existing_debts_paise")
    investments = pick("existing_investments", "existing_investments_paise")
    # Required money, and optional balances whose legacy value is unverified,
    # are never treated as zero: the user must (re-)enter them.
    unknown = [f for f, v in (("monthly_income", income), ("monthly_expenses", expenses)) if v is None]
    unknown += [f for f, col in (("existing_savings", "existing_savings_paise"),
                                 ("existing_debts", "existing_debts_paise"),
                                 ("existing_investments", "existing_investments_paise"))
                if f not in ov and _legacy_unverified(profile, f, col)]
    if unknown:
        raise ProfileIncomplete(unknown)
    # Blank optional balances count as 0 (disclosed via ``assumed_zero_inputs``).
    savings = 0 if savings is None else savings
    debts = 0 if debts is None else debts
    investments = 0 if investments is None else investments
    payment = pick("monthly_debt_payment", "monthly_debt_payment_paise")
    return {
        "income_paise": income,
        "expenses_paise": expenses,
        "savings_paise": savings,
        "investments_paise": investments,
        "debt_balance_paise": debts,
        "monthly_debt_payment_paise": payment,
        "credit_spend_paise": pick("monthly_credit_spend", "monthly_credit_spend_paise"),
        "credit_score": ov["credit_score"] if "credit_score" in ov else profile.credit_score,
    }


def snapshot_for(profile: FinancialProfile, overrides: Optional[Dict[str, Any]] = None) -> FinanceSnapshot:
    money = profile_money(profile, overrides)
    # Blank optional balances arrive here as an explicit, disclosed 0
    # (see ``assumed_zero_inputs``); unverified legacy values raised above.
    return build_snapshot(money,
                          owner_id=profile.user_id, profile_revision=profile.revision)


def to_agent_dict(profile: FinancialProfile, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Rupee-valued dict for the legacy agents/engines.  Floats here are for
    narrative/legacy heuristics only; authoritative figures come from the snapshot."""
    ov = overrides or {}
    m = profile_money(profile, ov)
    d = {
        "age": ov.get("age") or profile.age,
        "employment_type": ov.get("employment_type") or profile.employment_type,
        "monthly_income": paise_to_float(m["income_paise"]),
        "monthly_expenses": paise_to_float(m["expenses_paise"]),
        "existing_savings": paise_to_float(m["savings_paise"]),
        "existing_investments": paise_to_float(m["investments_paise"]),
        "existing_debts": paise_to_float(m["debt_balance_paise"]),
        "monthly_debt_payment": paise_to_float(m["monthly_debt_payment_paise"]),
        "risk_tolerance": ov.get("risk_tolerance") or profile.risk_tolerance,
        "investment_horizon": ov.get("investment_horizon") or profile.investment_horizon,
        "financial_goals": ov.get("financial_goals") if ov.get("financial_goals") is not None
                           else (profile.financial_goals or []),
        "credit_score": m["credit_score"],               # None == unknown
        "monthly_credit_spend": paise_to_float(m["credit_spend_paise"]),
        "top_spend_categories": ov.get("top_spend_categories") if ov.get("top_spend_categories") is not None
                                else (profile.top_spend_categories or []),
    }
    return d


def profile_to_response(profile: FinancialProfile) -> Dict[str, Any]:
    """Serialisable response dict including additive exact-money fields."""
    return {
        "id": profile.id, "user_id": profile.user_id, "revision": profile.revision,
        "money_schema_version": profile.schema_version or 1,
        "age": profile.age, "employment_type": profile.employment_type,
        "monthly_income": paise_to_float(profile.monthly_income_paise),
        "monthly_expenses": paise_to_float(profile.monthly_expenses_paise),
        "existing_savings": paise_to_float(profile.existing_savings_paise),
        "existing_investments": paise_to_float(profile.existing_investments_paise),
        "existing_debts": paise_to_float(profile.existing_debts_paise),
        "monthly_debt_payment": paise_to_float(profile.monthly_debt_payment_paise),
        "monthly_income_paise": profile.monthly_income_paise,
        "monthly_expenses_paise": profile.monthly_expenses_paise,
        "existing_savings_paise": profile.existing_savings_paise,
        "existing_investments_paise": profile.existing_investments_paise,
        "existing_debts_paise": profile.existing_debts_paise,
        "monthly_debt_payment_paise": profile.monthly_debt_payment_paise,
        "risk_tolerance": profile.risk_tolerance, "investment_horizon": profile.investment_horizon,
        "financial_goals": profile.financial_goals or [],
        "credit_score": profile.credit_score, "credit_score_source": profile.credit_score_source,
        "monthly_credit_spend": paise_to_float(profile.monthly_credit_spend_paise),
        "monthly_credit_spend_paise": profile.monthly_credit_spend_paise,
        "top_spend_categories": profile.top_spend_categories or [],
        "needs_reentry": needs_reentry(profile),
        "assumed_zero_inputs": input_notes(assumed_zero_inputs(profile)),
        "created_at": profile.created_at, "updated_at": profile.updated_at,
    }
