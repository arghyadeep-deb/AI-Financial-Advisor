"""Explicit user-selected hypotheses; no security or trading inputs."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[int, Field(strict=True, ge=-(10**18), le=10**18)]
Rate = Annotated[str, Field(pattern=r'^(?:0(?:\.[0-9]{1,12})?|[1-9](?:\.[0-9]{1,12})?|10(?:\.0{1,12})?)$')]


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    as_of: date
    currency: Literal['INR']
    units: Literal['paise']
    basis: Literal['standalone', 'consolidated']
    period_start: date
    period_end: date

    @model_validator(mode='after')
    def period_valid(self):
        if self.period_end < self.period_start:
            raise ValueError('invalid assumption period')
        return self


class RatioScenario(Scenario):
    kind: Literal['ratio']
    numerator_paise: Money | None
    denominator_paise: Money | None


class DCFScenario(Scenario):
    kind: Literal['dcf']
    cashflows_paise: Annotated[tuple[Money, ...], Field(max_length=100)] | None
    discount: Rate


class BondScenario(Scenario):
    kind: Literal['bond']
    face_paise: Annotated[int, Field(strict=True, gt=0, le=10**18)] | None
    coupon_paise: Annotated[int, Field(strict=True, ge=0, le=10**18)] | None
    years: Annotated[int, Field(strict=True, ge=1, le=100)] | None
    yield_rate: Rate

    @model_validator(mode='after')
    def payment_bound(self):
        if self.face_paise is not None and self.coupon_paise is not None and self.face_paise + self.coupon_paise > 10**18:
            raise ValueError('final annual payment exceeds supported paise bound')
        return self


ResearchScenario = Annotated[RatioScenario | DCFScenario | BondScenario, Field(discriminator='kind')]
