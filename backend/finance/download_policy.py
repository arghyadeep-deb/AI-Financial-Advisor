"""Optional short-lived signed grant; never substitutes for bearer authentication.

No public URL route exists. A caller must authenticate the owner on every use.
The document service rechecks ownership and source expiry after verification.
"""
from backend.models.models import utcnow
from datetime import timezone
from backend.services.statement_service import owned, read_document
from backend.models.models import StatementDocument, User
from fastapi import HTTPException


def _timestamp():
    # Persisted timestamps are naive UTC; never interpret them as host local time.
    return utcnow().replace(tzinfo=timezone.utc).timestamp()


def issue(db, owner, document_id, cipher, *, seconds=60):
    if type(seconds) is not int or not 1 <= seconds <= 300:
        raise ValueError('Download grants last at most 300 seconds')
    row = owned(db, StatementDocument, owner, document_id)
    if row.expires_at <= utcnow():
        raise HTTPException(410, 'Source document expired.')
    return cipher.seal(owner, 'source-download', {
        'document_id': document_id, 'expires': _timestamp() + seconds})


def read(db, authenticated_owner, document_id, token, cipher):
    user = db.get(User, authenticated_owner)
    if user is None or not user.is_active:
        raise HTTPException(404, 'Resource not found.')
    try:
        grant = cipher.unseal(authenticated_owner, 'source-download', token)
        if grant['document_id'] != document_id or grant['expires'] <= _timestamp():
            raise ValueError('Expired or mismatched grant')
    except (ValueError, KeyError, TypeError):
        raise HTTPException(404, 'Resource not found.') from None
    return read_document(db, authenticated_owner, document_id)
