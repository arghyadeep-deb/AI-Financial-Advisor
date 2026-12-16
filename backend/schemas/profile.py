"""Versioned UI progress and drafts, separate from saved-profile eligibility."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from backend.core.money import parse_rupees


EssentialStep = Literal["personal_details", "monthly_money", "balances"]
OptionalSection = Literal["investment_preferences", "credit", "goals"]


def _draft_money(value):
    # This new contract has no legacy numeric edge: reject JSON numbers before
    # any coercion, and keep exact decimal strings in the JSON store/response.
    if not isinstance(value, (str, Decimal)):
        raise ValueError("Draft money must be a decimal rupee string or null.")
    return format(parse_rupees(value), ".2f")


DraftMoney = Annotated[str, BeforeValidator(_draft_money)]


class OnboardingDraftEssentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: Optional[int] = Field(default=None, strict=True, ge=18, le=80)
    employment_type: Optional[Literal["salaried", "self_employed", "business", "student", "retired", "other"]] = None
    monthly_income: Optional[DraftMoney] = None
    monthly_expenses: Optional[DraftMoney] = None
    existing_savings: Optional[DraftMoney] = None
    existing_investments: Optional[DraftMoney] = None
    existing_debts: Optional[DraftMoney] = None
    monthly_debt_payment: Optional[DraftMoney] = None
    # Draft-only planning controls; they never override cashflow.v1 rules.
    reserve_months: Optional[int] = Field(default=None, strict=True, ge=0, le=36)
    monthly_reserve_funding: Optional[DraftMoney] = None
    # Optional form sections remain unknown until explicitly supplied.
    credit_score: Optional[int] = Field(default=None, strict=True, ge=300, le=900)
    monthly_credit_spend: Optional[DraftMoney] = None
    financial_goals: Optional[List[str]] = Field(default=None, max_length=20)

    @field_validator("*", mode="before")
    @classmethod
    def blank_is_unknown(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("monthly_income")
    @classmethod
    def income_is_not_negative_when_known(cls, value):
        # Zero is a valid declared income (e.g. a student); only negatives are refused.
        if value is not None and Decimal(value) < 0:
            raise ValueError("Monthly income cannot be negative.")
        return value


class OnboardingProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    expected_revision: int = Field(ge=0, strict=True)
    completed_essential_steps: List[EssentialStep] = Field(default_factory=list, max_length=3)
    completed_optional_sections: List[OptionalSection] = Field(default_factory=list, max_length=3)
    skipped_optional_sections: List[OptionalSection] = Field(default_factory=list, max_length=3)
    draft_essentials: OnboardingDraftEssentials = Field(default_factory=OnboardingDraftEssentials)

    @model_validator(mode="after")
    def consistent_steps(self):
        for values in (self.completed_essential_steps, self.completed_optional_sections,
                       self.skipped_optional_sections):
            if len(values) != len(set(values)):
                raise ValueError("A step or section may only appear once.")
        if set(self.completed_optional_sections) & set(self.skipped_optional_sections):
            raise ValueError("A section cannot be both completed and skipped.")
        return self


class OnboardingProgressResponse(BaseModel):
    schema_version: Literal[1] = 1
    revision: int
    completed_essential_steps: List[EssentialStep] = Field(default_factory=list)
    completed_optional_sections: List[OptionalSection] = Field(default_factory=list)
    skipped_optional_sections: List[OptionalSection] = Field(default_factory=list)
    draft_essentials: OnboardingDraftEssentials = Field(default_factory=OnboardingDraftEssentials)
    updated_at: Optional[datetime] = None
