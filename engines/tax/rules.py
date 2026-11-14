"""Retired arithmetic regression contract; no statutory pack is shipped here.

Unverified historical numbers exist only in excluded test fixtures. The new
synthetic framework does not import these values or accept this contract.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from backend.core.config import config

@dataclass(frozen=True)
class SalaryRules:
    version: str
    financial_year: str
    assessment_year: str
    regime: str
    standard_deduction_paise: int
    rebate_threshold_paise: int
    rebate_maximum_paise: int
    cess_bps: int
    slabs: tuple
    verified_on: str
    production_approved: bool
    sources: tuple

SALARY_FY2024_25 = None
if config.APP_ENV == 'test':
    fixture = Path(__file__).resolve().parents[2] / 'tests/fixtures/tax/legacy-unverified/salary-regression.json'
    values = json.loads(fixture.read_text(encoding='utf-8'))['parameters']
    SALARY_FY2024_25 = SalaryRules(**values)
