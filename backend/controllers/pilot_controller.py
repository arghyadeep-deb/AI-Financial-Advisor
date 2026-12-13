"""Free-pilot endpoints: mapped CSV import, manual dated credit entry, billing entitlement flag."""
from datetime import date, datetime
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy.orm import Session
from backend.core.config import config
from backend.core.background import read_statements_soon
from backend.core.database import get_db
from backend.core.dependencies import get_current_user
from backend.finance.importers import mapped
from backend.integrations.credit_bureau import get_adapter
from backend.models.models import ManualCreditEntry, StatementAccount, User
from backend.services import statement_service as service
from backend.services.credit import CreditEntry, describe as _describe, details as credit_details

router = APIRouter(tags=['Free pilot'])
CREDIT_STALE_DAYS = 90


class MappedPreview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    csv_text: str = Field(min_length=1, max_length=10 * 1024 * 1024)
    mapping: mapped.Mapping
    opening_rupees: str | None = Field(default=None, max_length=30)   # both or neither; exact, never inferred
    closing_rupees: str | None = Field(default=None, max_length=30)


class MappedUpload(MappedPreview):
    confirm: Literal[True]                      # explicit confirmation of the previewed result
    expected_rows: StrictInt = Field(ge=1)      # must equal the previewed row count


def _preview(payload):
    try:
        opening = None if payload.opening_rupees in (None, '') else mapped.balance_paise(payload.opening_rupees)
        closing = None if payload.closing_rupees in (None, '') else mapped.balance_paise(payload.closing_rupees)
        return mapped.preview(payload.csv_text.encode('utf-8'), payload.mapping,
                              max_rows=config.STATEMENT_MAX_ROWS, max_bytes=config.STATEMENT_MAX_BYTES,
                              opening_paise=opening, closing_paise=closing)
    except mapped.MappingError as exc:
        code = str(exc)
        message = ('Scanned documents and photos are not supported yet. Export a CSV from your bank instead.'
                   if code == 'unsupported_scanned_or_image' else 'The file could not be read: ' + code)
        raise HTTPException(422, {'code': code, 'message': message})


@router.post('/statement-accounts/{account_id}/mapped-preview')
def mapped_preview(account_id: str, payload: MappedPreview, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    service.enabled()
    service.owned(db, StatementAccount, user.id, account_id)
    result = _preview(payload)
    result.pop('all_rows')                      # bounded sample only; a preview stores nothing
    return result


@router.post('/statement-accounts/{account_id}/mapped-uploads', status_code=202)
def mapped_upload(account_id: str, payload: MappedUpload, background: BackgroundTasks, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    service.enabled()
    account = service.owned(db, StatementAccount, user.id, account_id)
    result = _preview(payload)
    if not result['ok']:
        raise HTTPException(422, {'code': 'validation_failed', 'message': 'Fix the listed rows first.',
                                  'errors': result['errors'][:20]})
    if result['row_count'] != payload.expected_rows:
        raise HTTPException(409, 'The file no longer matches the preview you confirmed.')
    out = service.describe(service.upload(db, user.id, account.id, mapped.to_canonical(account.token, result)))
    background.add_task(read_statements_soon)
    return out


@router.post('/credit/manual', status_code=201)
def credit_add(payload: CreditEntry, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.as_of > date.today():
        raise HTTPException(422, 'The as-of date cannot be in the future.')
    row = ManualCreditEntry(id=str(uuid4()), user_id=user.id, score=payload.score, bureau_label=payload.bureau_label,
                            as_of=datetime.combine(payload.as_of, datetime.min.time()), source='user_reported',
                            details=credit_details(payload))
    db.add(row)
    db.commit()
    return _describe(row)


@router.get('/credit/manual')
def credit_latest(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ManualCreditEntry).filter_by(user_id=user.id).order_by(
        ManualCreditEntry.as_of.desc(), ManualCreditEntry.created_at.desc()).limit(50).all()
    adapter = get_adapter()
    return {'latest': _describe(rows[0] if rows else None), 'history': [_describe(r) for r in rows],
            'provider': {'status': adapter.status, 'reason': adapter.reason}}


@router.get('/billing/entitlement')
def entitlement(user: User = Depends(get_current_user)):
    from backend.services import entitlements
    return entitlements.describe()          # server-side only; nothing the client sends can change it
