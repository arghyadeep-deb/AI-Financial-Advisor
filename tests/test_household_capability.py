"""Household capability: disabled, empty and data are distinct, authenticated and computed from the caller's rows."""
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from backend.core.config import config
from backend.schemas import household as h
from backend.services import household_service as service
from tests.test_stage_c_statements import setup, synthetic_config  # noqa: F401


@pytest.fixture
def enabled(monkeypatch, synthetic_config):  # noqa: F811
    monkeypatch.setattr(config, 'SYNTHETIC_HOUSEHOLDS_ENABLED', True)


def test_disabled_when_flag_off_even_with_rows(monkeypatch, db_engine, synthetic_config):  # noqa: F811
    monkeypatch.setattr(config, 'SYNTHETIC_HOUSEHOLDS_ENABLED', False)
    with Session(db_engine) as db:
        user, _ = setup(db)
        assert service.capability(db, user.id)['state'] == 'disabled'


def test_disabled_in_production_like_builds(monkeypatch, db_engine, synthetic_config):  # noqa: F811
    monkeypatch.setattr(config, 'SYNTHETIC_HOUSEHOLDS_ENABLED', True)
    with Session(db_engine) as db:
        user, _ = setup(db)
        monkeypatch.setattr(type(config), 'is_production_like', property(lambda self: True))
        assert service.capability(db, user.id)['state'] == 'disabled'


def test_enabled_without_rows_is_empty_then_data(enabled, db_engine):
    with Session(db_engine) as db:
        user, _ = setup(db)
        assert service.capability(db, user.id)['state'] == 'empty'
        payload = h.NetWorthWrite(expected_revision=0, idempotency_key=str(uuid4()), reason='Synthetic capability check',
                                  data={'observations': []})
        service.write(db, user.id, 'networth', payload)
        assert service.capability(db, user.id)['state'] == 'data'


def test_capability_response_never_contains_other_accounts_data(enabled, db_engine):
    with Session(db_engine) as db:
        owner, _ = setup(db)
        payload = h.NetWorthWrite(expected_revision=0, idempotency_key=str(uuid4()), reason='Synthetic owner book',
                                  data={'observations': []})
        service.write(db, owner.id, 'networth', payload)
        body = service.capability(db, owner.id + 999)
        assert set(body) == {'feature', 'state'} and body['state'] == 'empty'


def test_protection_capability_ignores_networth_rows(enabled, db_engine):
    with Session(db_engine) as db:
        user, _ = setup(db)
        payload = h.NetWorthWrite(expected_revision=0, idempotency_key=str(uuid4()), reason='Synthetic net worth only',
                                  data={'observations': []})
        service.write(db, user.id, 'networth', payload)
        assert service.capability(db, user.id)['state'] == 'data'
        assert service.capability(db, user.id, 'protection') == {'feature': 'protection', 'state': 'empty'}
        assert service.capability(db, user.id, 'networth')['state'] == 'data'
