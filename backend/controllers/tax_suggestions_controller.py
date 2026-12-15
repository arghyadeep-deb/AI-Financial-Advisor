"""Educational FY 2026-27 tax suggestions (owner's invite-only pilot). Separate from the test-only /tax review."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from backend.core.database import get_db
from backend.core.dependencies import get_current_user
from backend.models.models import User
from backend.schemas.tax_suggestions import TaxSuggestionWrite
from backend.services import tax_suggestions_service as service

router = APIRouter(tags=['Tax suggestions (pilot preview)'])


@router.get('/capabilities/tax-suggestions')
def tax_suggestions_capability(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    return service.capability(db, user.id)


@router.get('/tax-suggestions')
def tax_suggestions_read(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    return service.view(db, user.id)


@router.put('/tax-suggestions')
def tax_suggestions_write(payload: TaxSuggestionWrite, response: Response,
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    return service.save(db, user.id, payload)
