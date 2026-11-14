"""Offline research contract and exact scenario arithmetic; live adapter disabled."""
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from datetime import date


class ResearchFact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    instrument_id: str = Field(min_length=1)
    exchange: str = Field(min_length=1)
    currency: Literal["INR"]
    period: str = Field(min_length=1)
    basis: Literal["standalone", "consolidated"]
    units: Literal["paise"]
    restated: bool
    price_date: date
    source_id: str = Field(min_length=1)
    source_version: int = Field(gt=0)
    value: int | None = Field(ge=0, strict=True)


def ratio(numerator: ResearchFact, denominator: ResearchFact) -> Decimal | None:
    keys = ("instrument_id", "exchange", "currency", "period", "basis", "units", "restated", "price_date")
    if any(getattr(numerator, k) != getattr(denominator, k) for k in keys):
        raise ValueError("incompatible research facts")
    if numerator.value is None or denominator.value in (None, 0):
        return None
    return Decimal(numerator.value) / Decimal(denominator.value)


def discounted_scenario(cashflows: tuple[int, ...], discount: Decimal) -> dict:
    from engines.research import discounted_cashflows
    return discounted_cashflows(cashflows, discount)


class DisabledMarketAdapter:
    def fetch(self, instrument_id: str):
        return {"status": "unavailable", "reason": "Licensed feed and research release review required"}
