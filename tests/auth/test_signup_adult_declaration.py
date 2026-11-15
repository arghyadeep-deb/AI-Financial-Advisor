"""Signup records an unverified adult self-declaration; nothing is backfilled for older accounts."""
import uuid

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from backend.models.models import User
from backend.services.auth_service import AuthService
from backend.services.household_service import ADULT_SIGNUP_ASSURANCE, ADULT_SIGNUP_STATEMENT_VERSION
from backend.services.privacy.lifecycle import SuppressionJournal, delete_owned, export_owned
from tests.credit.test_manual_evidence import _alembic_cfg

PW = "Correct-Horse-9"


def _body(**over):
    body = {"email": f"adult-{uuid.uuid4().hex[:8]}@example.com", "full_name": "Fictional Adult",
            "password": PW, "adult_confirmed": True}
    body.update(over)
    return body


@pytest.mark.parametrize("value", [False, "true", 1, "yes", None])
def test_signup_refused_unless_adult_confirmed_is_exactly_true(client, db_engine, value):
    body = _body(adult_confirmed=value)
    r = client.post("/auth/signup", json=body)
    assert r.status_code == 422, r.text
    with Session(db_engine) as db:
        assert db.query(User).filter_by(email=body["email"]).first() is None


def test_signup_refused_when_field_missing_with_clear_message(client):
    body = _body()
    del body["adult_confirmed"]
    r = client.post("/auth/signup", json=body)
    assert r.status_code == 422
    assert "adult_confirmed" in r.text


def test_false_gives_clear_message(client):
    r = client.post("/auth/signup", json=_body(adult_confirmed=False))
    assert r.status_code == 422
    assert "18 or older" in r.text


def test_service_refuses_without_true(db_engine):
    with Session(db_engine) as db:
        with pytest.raises(Exception) as err:
            AuthService(db).signup("svc@example.com", "Fictional", PW, False)
        assert getattr(err.value, "status_code", None) == 422


def test_declaration_is_stored_as_unverified(client, db_engine):
    body = _body()
    assert client.post("/auth/signup", json=body).status_code == 200
    with Session(db_engine) as db:
        user = db.query(User).filter_by(email=body["email"]).one()
        assert user.adult_declared_at is not None
        assert user.adult_statement_version == ADULT_SIGNUP_STATEMENT_VERSION
        assert user.adult_assurance == ADULT_SIGNUP_ASSURANCE == "self_declared_unverified"


def test_owned_export_contains_declaration_and_deletion_clears_it(client, db_engine, tmp_path):
    body = _body()
    assert client.post("/auth/signup", json=body).status_code == 200
    with Session(db_engine) as db:
        user = db.query(User).filter_by(email=body["email"]).one()
        out = export_owned(db, user, PW)
        decl = out["account"]["adult_declaration"]
        assert decl["assurance"] == "self_declared_unverified"
        assert decl["statement_version"] == ADULT_SIGNUP_STATEMENT_VERSION
        assert decl["declared_at"] is not None
        delete_owned(db, user, PW, SuppressionJournal(tmp_path / "journal.db"))
        db.refresh(user)
        assert user.adult_declared_at is user.adult_statement_version is user.adult_assurance is None


def test_migration_0290_upgrade_downgrade_and_no_backfill(tmp_path):
    url = "sqlite:///" + (tmp_path / "adult.db").as_posix()
    cfg = _alembic_cfg(url)
    command.upgrade(cfg, "0260")
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO users (id,email,full_name,hashed_password,is_active,created_at) "
                        "VALUES (1,'old@example.com','Synthetic','fake',1,'2026-11-01')"))
    command.upgrade(cfg, "0290")
    cols = {c["name"] for c in inspect(engine).get_columns("users")}
    assert {"adult_declared_at", "adult_statement_version", "adult_assurance"} <= cols
    with engine.begin() as db:
        row = db.execute(text("SELECT adult_declared_at, adult_statement_version, adult_assurance FROM users")).one()
        assert tuple(row) == (None, None, None)
        db.execute(text("UPDATE users SET adult_declared_at='2026-11-02'"))
    with engine.begin() as db:
        db.execute(text("UPDATE users SET adult_declared_at='2026-11-02', adult_assurance='self_declared_unverified'"))
    command.downgrade(cfg, "0260")        # keeps the columns and the recorded declaration
    with engine.begin() as db:
        row = db.execute(text("SELECT adult_declared_at, adult_assurance FROM users")).one()
        assert row[0] is not None and row[1] == "self_declared_unverified"
    command.upgrade(cfg, "0290")          # idempotent re-upgrade
    assert {"adult_declared_at", "adult_statement_version", "adult_assurance"} <= {
        c["name"] for c in inspect(engine).get_columns("users")}
    engine.dispose()
