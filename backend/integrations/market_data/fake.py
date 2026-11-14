"""Exact synthetic financial-data contract. Missing/stale values stay null."""
from datetime import date
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.knowledge.registry import Registry


class FinancialRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra='forbid')
    instrument_id: str = Field(min_length=1, max_length=80)
    exchange: str = Field(min_length=1, max_length=40)
    currency: Literal['INR']
    period_start: date
    period_end: date
    basis: Literal['standalone', 'consolidated']
    metric: Literal['price', 'revenue', 'earnings', 'debt', 'equity', 'cashflow']
    units: Literal['paise']
    restated: bool

    @model_validator(mode='after')
    def period_valid(self):
        if self.period_end < self.period_start:
            raise ValueError('invalid reporting period')
        return self


class FinancialDatum(FinancialRequest):
    value_paise: int | None = Field(strict=True, default=None, ge=-(10**18), le=10**18)
    data_date: date
    expires: date
    source_id: str = Field(min_length=1)
    source_version: int = Field(gt=0, strict=True)
    provider: Literal['fake'] = 'fake'

    @model_validator(mode='after')
    def dates_valid(self):
        if self.data_date < self.period_end or self.expires <= self.data_date:
            raise ValueError('invalid observation dates')
        return self

    def evidence_text(self):
        """Canonical fixture claim: its source must support this exact observation."""
        return json.dumps(self.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))


class FakeMarketProvider:
    def __init__(self, observations: tuple[FinancialDatum, ...], registry: Registry):
        self._registry = registry
        self._observations = tuple(observations)
        keys = [tuple(v.model_dump(include=set(FinancialRequest.model_fields)).values()) for v in observations]
        if len(keys) != len(set(keys)):
            raise ValueError('ambiguous financial observations')

    def fetch(self, request: FinancialRequest, *, owner_id: int, as_of: date):
        if type(owner_id) is not int or owner_id <= 0:
            raise ValueError('authenticated positive owner required')
        result = {'status': 'unavailable', 'value_paise': None, 'risk_rating': None,
                  'provider': 'fake', 'as_of': as_of, 'source': None, 'reason': 'missing_or_mismatched'}
        for datum in self._observations:
            if datum.model_dump(include=set(FinancialRequest.model_fields)) != request.model_dump():
                continue
            if not datum.data_date <= as_of < datum.expires:
                return dict(result, reason='stale_or_future')
            source = self._registry.resolve(datum.source_id, datum.source_version, 'research',
                                            owner_id=owner_id, as_of=as_of)
            if source is None or source.text != datum.evidence_text():
                return dict(result, reason='unauthorized_or_unsupported_source')
            provenance = {k: getattr(source, k) for k in
                          ('source_id', 'version', 'title', 'published', 'fetched', 'effective', 'expires', 'content_hash')}
            provenance.update(url=str(source.url), data_date=datum.data_date,
                              data_expires=datum.expires)
            return dict(result, status='complete' if datum.value_paise is not None else 'unavailable',
                        value_paise=datum.value_paise, source=provenance,
                        reason=None if datum.value_paise is not None else 'missing_value',
                        observation=datum.model_dump(mode='json'))
        return result
