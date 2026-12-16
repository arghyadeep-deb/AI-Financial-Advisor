"""Manual evidence only. Neither a score estimator nor a loan eligibility service."""
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from backend.core.india_date import india_date_of
from pydantic_core import PydanticCustomError
from engines.credit_bands import GOOD_FROM, SCALE_MAX, SCALE_MIN, STALE_AFTER_DAYS, band_for


def india_today():
    """Today's date in India. The server clock runs on UTC, which is still yesterday until 05:30 IST."""
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()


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
        if self.scale_min >= self.scale_max:
            raise PydanticCustomError('scale_invalid', 'The lowest possible score must be below the highest.')
        if self.score is not None and not self.scale_min <= self.score <= self.scale_max:
            raise PydanticCustomError(
                'score_out_of_range',
                'Enter a score from {low} to {high}.' + (' Most Indian credit bureau scores run from 300 to 900.'
                    if (self.scale_min, self.scale_max) == (SCALE_MIN, SCALE_MAX) else ''),
                {'low': self.scale_min, 'high': self.scale_max})
        if self.as_of > india_today():
            raise ValueError('The as-of date cannot be in the future')
        return self


def details(payload):
    return payload.model_dump(mode='json', exclude={'score', 'bureau_label', 'as_of'})


def describe(entry, *, today=None):
    if entry is None:
        return {'status': 'unknown', 'score': None, 'as_of': None, 'source': None}
    age = ((today or date.today()) - entry.as_of.date()).days
    status = 'unknown' if entry.score is None else 'stale' if age > STALE_AFTER_DAYS else 'current'
    data = entry.details or {}
    cards = []
    for card in data.get('cards', []):
        balance, limit = card['balance_paise'], card['limit_paise']
        utilization = (str(Decimal(balance) * 100 / Decimal(limit))
                       if balance is not None and limit is not None and age <= STALE_AFTER_DAYS else None)
        cards.append({**card, 'utilization_percent': utilization,
                      'source': entry.source, 'as_of': entry.as_of.date().isoformat(),
                      'status': 'stale' if age > STALE_AFTER_DAYS else 'user_reported'})
    return {'id': entry.id, 'status': status, 'score': entry.score, 'bureau_label': entry.bureau_label,
        'as_of': entry.as_of.date().isoformat(), 'age_days': age, 'source': entry.source,
        'verification': 'unverified', 'scale_min': data.get('scale_min'), 'scale_max': data.get('scale_max'),
        'evidence_reference': data.get('evidence_reference'), 'cards': cards,
        'discrepancy': data.get('discrepancy'),
        'discrepancy_status': 'user_reported_requires_bureau_review' if data.get('discrepancy') else None,
        'dispute_route': 'https://www.cibil.com/consumer-dispute-resolution' if
            (entry.bureau_label or '').strip().casefold() == 'cibil' else None,
        'dispute_next_action': 'Contact the issuing bureau through its official dispute process. No correction or score improvement is promised.',
        'entered_on': india_date_of(entry.created_at).isoformat() if isinstance(entry.created_at, datetime) else None,
        'trend': None, 'trend_status': 'unavailable_manual_observations_not_normalized',
        'loan_eligibility': None,
        'note': 'User-reported and unverified.' + (' Older than 90 days; please update it.' if age > STALE_AFTER_DAYS else '')}


HEALTH_POINTS_MAX = 10


def health_points(score):
    """Points the credit part of Advisor's health score gives this score (same rule as the health engine)."""
    from engines.financial_health_engine import FinancialHealthEngine
    return None if score is None else FinancialHealthEngine._score_credit_score(score)


def _on_usual_scale(scale_min, scale_max):
    """Legacy entries carry no scale; they were typed on the usual 300 to 900 one."""
    return (scale_min in (None, SCALE_MIN)) and (scale_max in (None, SCALE_MAX))


def shown_score(profile_score, latest):
    """The ONE credit score the Credit page shows, with where it came from and its band.

    ``profile_score`` is the score on the profile (the one Advisor's health score and the chat use);
    ``latest`` is ``describe()`` of the newest dated entry, or None. Rules:
    - nothing anywhere: no score, never a guess;
    - only a dated entry: that entry, flagged as not counted in the health score;
    - only the profile: the profile score, with no date;
    - both, same number: the dated entry (it carries the date), counted in the health score;
    - both, different (or the newest entry says "I don't know"): the profile score, because the health
      score uses it, with the differing entry reported as a mismatch to fix.
    The band comes from engines/credit_bands.py, so the page, the health score and the chat use the same word.
    """
    entry = latest if latest and latest.get('score') is not None else None
    dated = latest if latest and latest.get('as_of') else None
    base = {'score': None, 'source': None, 'as_of': None, 'entered_on': None, 'bureau_label': None,
            'status': 'unknown', 'age_days': None, 'stale_after_days': STALE_AFTER_DAYS,
            'counts_for_health': False, 'health_points': None,
            'health_points_max': HEALTH_POINTS_MAX, 'profile_score': profile_score,
            'scale_min': None, 'scale_max': None, 'band': None, 'good_from': GOOD_FROM,
            'mismatch': False, 'other_entry': None}

    def from_entry(counts):
        usual = _on_usual_scale(entry.get('scale_min'), entry.get('scale_max'))
        return {**base, 'score': entry['score'], 'source': 'manual', 'as_of': entry.get('as_of'),
                'entered_on': entry.get('entered_on'), 'bureau_label': entry.get('bureau_label'),
                'status': entry.get('status') or 'current', 'age_days': entry.get('age_days'),
                'counts_for_health': counts,
                'health_points': health_points(profile_score) if counts else None,
                'scale_min': entry.get('scale_min'), 'scale_max': entry.get('scale_max'),
                'band': band_for(entry['score']) if usual else None}

    if profile_score is None:
        return from_entry(False) if entry else base
    if entry and entry['score'] == profile_score and _on_usual_scale(entry.get('scale_min'), entry.get('scale_max')):
        return from_entry(True)
    out = {**base, 'score': profile_score, 'source': 'profile', 'status': 'undated',
           'counts_for_health': True, 'health_points': health_points(profile_score),
           'scale_min': SCALE_MIN, 'scale_max': SCALE_MAX, 'band': band_for(profile_score)}
    if dated:   # the newest dated entry says something else: a different number, or "I don't know"
        out['mismatch'] = True
        out['other_entry'] = {'score': dated.get('score'), 'as_of': dated.get('as_of'),
                              'bureau_label': dated.get('bureau_label')}
    return out


def newer_entry(db, user_id, entry):
    """The owner's entry dated AFTER ``entry`` (newest first), or None when ``entry`` is the latest-dated one.

    A backdated entry (an older score typed in later) belongs in history only: the current score,
    the one on the profile that Health uses, follows the latest-dated entry. Ties on the date are
    not backdated, since the newest entry on the same day is what ``credit_view`` shows as latest.
    """
    from backend.models.models import ManualCreditEntry
    return db.query(ManualCreditEntry).filter(ManualCreditEntry.user_id == user_id,
        ManualCreditEntry.id != entry.id, ManualCreditEntry.as_of > entry.as_of).order_by(
        ManualCreditEntry.as_of.desc(), ManualCreditEntry.created_at.desc()).first()


def saved_entry(db, user_id, entry):
    """``describe()`` of a just-saved entry, plus whether it is backdated and should leave the current score alone."""
    newer = newer_entry(db, user_id, entry)
    return {**describe(entry), 'backdated': newer is not None,
            'updates_current_score': newer is None,
            'latest_dated': None if newer is None else {'score': newer.score, 'as_of': newer.as_of.date().isoformat()}}


def credit_view(db, user_id):
    """Everything the Credit page reads, from the same rows the chat reads. Owner-scoped."""
    from backend.integrations.credit_bureau import get_adapter
    from backend.models.models import FinancialProfile, ManualCreditEntry
    rows = db.query(ManualCreditEntry).filter_by(user_id=user_id).order_by(
        ManualCreditEntry.as_of.desc(), ManualCreditEntry.created_at.desc()).limit(50).all()
    adapter = get_adapter()
    latest = describe(rows[0] if rows else None)
    profile = db.query(FinancialProfile).filter_by(user_id=user_id).first()
    return {'latest': latest, 'history': [describe(r) for r in rows],
            'shown': shown_score(profile.credit_score if profile else None, latest),
            'provider': {'status': adapter.status, 'reason': adapter.reason}}


def chat_credit_line(shown):
    """The credit-score fact the chat is given: the same score, band and wording the Credit page shows."""
    if not shown or shown.get('score') is None:
        return 'UNKNOWN - never guess (no score entered yet)'
    score, band = shown['score'], shown.get('band')
    words = [str(score)]
    if band:
        words.append(f"{band['label']} band, {band['range']} on the usual 300 to 900 range")
    elif shown.get('scale_min') is not None and shown.get('scale_max') is not None:
        words.append(f"on a {shown['scale_min']} to {shown['scale_max']} scale, so no 300 to 900 band")
    words.append('typed by the user, not checked with a credit bureau')
    if shown.get('as_of'):
        words.append(f"score date {shown['as_of']}")
        if shown.get('status') == 'stale':
            words.append(f"OUT OF DATE: older than {STALE_AFTER_DAYS} days, ask them to add a newer one")
    else:
        words.append('no date recorded')
    if not shown.get('counts_for_health'):
        words.append('NOT on their profile, so the health score leaves the credit part out')
    elif shown.get('mismatch'):
        other = shown.get('other_entry') or {}
        said = 'says they do not know their score' if other.get('score') is None else f"says {other.get('score')}"
        words.append(f"their newest dated entry on the Credit page {said}; the health score uses {score}")
    return f"{words[0]} ({'; '.join(words[1:])})"
