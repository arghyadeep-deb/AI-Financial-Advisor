from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.controllers.statement_controller import router
from backend.core.database import get_db
from backend.core.dependencies import get_current_user
from backend.models.models import User


def statement_review_receipt(client, import_id, *, headers=None, owner_id=None):
    """Read every rows page and retain its unchanged source-snapshot digest.

    Service tests use an isolated router with their existing session and owner;
    API tests use their authenticated client. Both read the real GET endpoint.
    """
    if isinstance(client, Session):
        db = client
        owner = db.get(User, owner_id)
        assert owner is not None
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user] = lambda: owner
        with TestClient(app) as api:
            return statement_review_receipt(api, import_id)

    reviewed_row_ids = []
    review_digest = None
    offset = 0
    while True:
        response = client.get(f'/statement-imports/{import_id}/rows', headers=headers,
                              params={'offset': offset, 'limit': 100})
        assert response.status_code == 200, response.text
        page = response.json()
        if not page:
            break
        if review_digest is None:
            review_digest = page[0]['review_digest']
        assert all(row['review_digest'] == review_digest for row in page), 'Source changed during review'
        reviewed_row_ids.extend(row['id'] for row in page)
        offset += len(page)
    assert len(reviewed_row_ids) == len(set(reviewed_row_ids)), 'Review contains duplicate row IDs'
    return {'reviewed_row_ids': reviewed_row_ids, 'review_digest': review_digest}
