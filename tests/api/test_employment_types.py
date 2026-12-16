"""Employment type values: every dropdown option must pass backend validation."""
import pytest
from pydantic import ValidationError

from backend.schemas.profile import OnboardingDraftEssentials
from backend.schemas.schemas import FinancialProfileRequest
from engines.risk_engine import RiskEngine

NEW_VALUES = ["student", "retired", "other"]
BASE = {"age": 30, "monthly_income": "65000.00", "monthly_expenses": "55000.00",
        "risk_tolerance": "moderate", "investment_horizon": "long"}
ALL_VALUES = ["salaried", "self_employed", "business"] + NEW_VALUES


@pytest.mark.parametrize("value", ALL_VALUES)
def test_saved_profile_accepts_employment(value):
    req = FinancialProfileRequest(**{**BASE, "employment_type": value})
    assert req.employment_type == value


@pytest.mark.parametrize("value", ["freelancer", "", "Student"])
def test_saved_profile_rejects_unknown_employment(value):
    with pytest.raises(ValidationError):
        FinancialProfileRequest(**{**BASE, "employment_type": value})


@pytest.mark.parametrize("value", ALL_VALUES)
def test_onboarding_draft_accepts_employment(value):
    assert OnboardingDraftEssentials(employment_type=value).employment_type == value


@pytest.mark.parametrize("value", NEW_VALUES)
def test_risk_engine_scores_new_employment_explicitly(value):
    engine = RiskEngine()
    result = engine.calculate_risk_score({"age": 30, "employment_type": value,
                                          "investment_horizon": "long", "risk_tolerance": "moderate"})
    assert isinstance(result, dict)
