"""Owner-entered inputs for the educational FY 2026-27 tax estimate (pilot preview only)."""
from pydantic import Field, StrictBool, StrictInt
from backend.schemas.statements import Contract
from backend.schemas.planning import Money


class TaxSuggestionInputs(Contract):
    annual_salary_paise: Money = 0
    other_income_paise: Money = 0
    age: StrictInt = Field(ge=18, le=120)
    hra_exemption_paise: Money = 0
    home_loan_interest_paise: Money = 0
    section_80c_paise: Money = 0
    nps_80ccd1b_paise: Money = 0
    health_self_paise: Money = 0
    health_parents_paise: Money = 0
    parents_senior: StrictBool = False


class TaxSuggestionWrite(Contract):
    expected_revision: StrictInt = Field(ge=0)
    idempotency_key: str = Field(min_length=8, max_length=64, pattern=r'^[A-Za-z0-9._:-]+$')
    inputs: TaxSuggestionInputs
