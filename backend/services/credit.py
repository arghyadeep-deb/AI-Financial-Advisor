"""Manual evidence only. Neither a score estimator nor a loan eligibility service."""
from datetime import date
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


class CardObservation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    label: str = Field(min_length=1, max_length=40)
    balance_paise: StrictInt | None = Field(default=None, ge=0, le=10**13)
    limit_paise: StrictInt | None = Field(default=None, gt=0, le=10**13)
    minimum_due_paise: StrictInt | None = Field(default=None, ge=0, le=10**13)
    due_date: date | None = None


class CreditEntry(BaseModel):
    model_config = ConfigDict(extra='forbid')
    score: StrictInt | None = Field(default=None, ge=0, le=10000)
    bureau_label: str | None = Field(default=None, min_length=1, max_length=40)
    as_of: date
    scale_min: StrictInt = Field(default=300, ge=0, le=10000)
    scale_max: StrictInt = Field(default=900, ge=1, le=10000)
    evidence_reference: str | None = Field(default=None, min_length=1, max_length=80,
        pattern=r'^[A-Za-z0-9_-]+$')  # local reference label, never an uploaded report or URL
    discrepancy: str | None = Field(default=None, min_length=1, max_length=200)
    cards: list[CardObservation] = Field(default_factory=list, max_length=20)

    @model_validator(mode='after')
    def valid_scale(self):
        if self.scale_min >= self.scale_max or (self.score is not None and
                not self.scale_min <= self.score <= self.scale_max):
            raise ValueError('Score must be within the declared scale')
        if self.as_of > date.today():
            raise ValueError('The as-of date cannot be in the future')
        return self


def details(payload):
    return payload.model_dump(mode='json', exclude={'score', 'bureau_label', 'as_of'})


def describe(entry, *, today=None):
    if entry is None:
        return {'status': 'unknown', 'score': None, 'as_of': None, 'source': None}
    age = ((today or date.today()) - entry.as_of.date()).days
    status = 'unknown' if entry.score is None else 'stale' if age > 90 else 'current'
    data = entry.details or {}
    cards = []
    for card in data.get('cards', []):
        balance, limit = card['balance_paise'], card['limit_paise']
        utilization = (str(Decimal(balance) * 100 / Decimal(limit))
                       if balance is not None and limit is not None and age <= 90 else None)
        cards.append({**card, 'utilization_percent': utilization,
                      'source': entry.source, 'as_of': entry.as_of.date().isoformat(),
                      'status': 'stale' if age > 90 else 'user_reported'})
    return {'id': entry.id, 'status': status, 'score': entry.score, 'bureau_label': entry.bureau_label,
        'as_of': entry.as_of.date().isoformat(), 'age_days': age, 'source': entry.source,
        'verification': 'unverified', 'scale_min': data.get('scale_min'), 'scale_max': data.get('scale_max'),
        'evidence_reference': data.get('evidence_reference'), 'cards': cards,
        'discrepancy': data.get('discrepancy'),
        'discrepancy_status': 'user_reported_requires_bureau_review' if data.get('discrepancy') else None,
        'dispute_route': 'https://www.cibil.com/consumer-dispute-resolution' if
            (entry.bureau_label or '').strip().casefold() == 'cibil' else None,
        'dispute_next_action': 'Contact the issuing bureau through its official dispute process. No correction or score improvement is promised.',
        'trend': None, 'trend_status': 'unavailable_manual_observations_not_normalized',
        'loan_eligibility': None,
        'note': 'User-reported and unverified.' + (' Older than 90 days; please update it.' if age > 90 else '')}
