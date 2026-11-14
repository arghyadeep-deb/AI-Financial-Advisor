"""Offline failure/authorization experiments over isolated migrated databases."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.core import data_inventory
from backend.core.field_encryption import FieldCipher
from backend.finance.scanner import check, Verdict, SyntheticScanner
from backend.finance.storage_fake import MemoryStorage
from backend.models.models import WorkItem, StatementImport, StatementRow, utcnow
from backend.workers import queue, statements
from tests.test_stage_b import signup
from tests.test_stage_c_statements import setup, load, synthetic_config  # noqa: F401


def test_inventory_requires_explicit_entry_for_every_new_model(db_engine):
    catalog = data_inventory.load()
    from sqlalchemy import inspect
    data_inventory.validate(catalog, model_tables=set(inspect(db_engine).get_table_names()) - {'alembic_version'})
    with pytest.raises(ValueError, match='coverage'):
        data_inventory.validate(catalog, model_tables=set(data_inventory.Base.metadata.tables) | {'new_model'})
    with pytest.raises(ValueError, match='Uninventoried'):
        data_inventory.retention('new_store')
    broken = deepcopy(catalog)
    broken['entries'][0]['retention']['seconds'] = -1
    with pytest.raises(ValueError, match='duration'):
        data_inventory.validate(broken)
    assert data_inventory.retention('private_object_storage')['seconds'] == 2592000


def test_field_rotation_binding_tamper_missing_key_and_null():
    old_key, new_key = Fernet.generate_key(), Fernet.generate_key()
    old = FieldCipher({'old': old_key}, 'old')
    value = old.seal(1, 'synthetic-field', {'paise': 123, 'unknown': None})
    both = FieldCipher({'old': old_key, 'new': new_key}, 'new')
    rotated = both.rotate(1, 'synthetic-field', value)
    new = FieldCipher({'new': new_key}, 'new')
    assert new.unseal(1, 'synthetic-field', rotated) == {'paise': 123, 'unknown': None}
    assert both.seal(1, 'synthetic-field', None) is None
    assert both.rotate(1, 'synthetic-field', None) is None
    for owner, field, token in [(2, 'synthetic-field', rotated), (1, 'other', rotated),
                                (1, 'synthetic-field', value), (1, 'synthetic-field', rotated[:-4] + 'xxxx')]:
        with pytest.raises(ValueError):
            new.unseal(owner, field, token)


@pytest.mark.parametrize('verdict,expected', [(Verdict(True), None), (Verdict(False), 'quarantined_scan'),
                                            (None, 'scanner_unavailable'), (Verdict(1), 'scanner_unavailable')])
def test_scanner_verdicts(verdict, expected):
    class Fake:
        def scan(self, content, *, timeout_seconds):
            assert timeout_seconds == 1
            return verdict
    assert check(b'fictional', Fake(), max_bytes=20, timeout_seconds=1) == expected


def test_scanner_missing_exception_deadline_size_and_extraction_denial(monkeypatch):
    from backend.workers import parser_runtime
    class Broken:
        def scan(self, *args, **kwargs):
            raise RuntimeError('synthetic payload must never escape')
    assert check(b'x', None, max_bytes=1, timeout_seconds=1) == 'scanner_unavailable'
    assert check(b'x', Broken(), max_bytes=1, timeout_seconds=1) == 'scanner_unavailable'
    ticks = iter([0, 2])
    assert check(b'x', SyntheticScanner(), max_bytes=1, timeout_seconds=1, clock=lambda: next(ticks)) == 'scanner_timeout'
    assert check(b'xx', SyntheticScanner(), max_bytes=1, timeout_seconds=1) == 'file_too_large'
    monkeypatch.setattr(parser_runtime.subprocess, 'run', lambda *a, **k: pytest.fail('unscanned bytes extracted'))
    assert parser_runtime.extract(b'x', scanner=Broken()) == {'ok': False, 'error_code': 'scanner_unavailable'}
    assert parser_runtime.extract(b'EICAR')['error_code'] == 'quarantined_scan'


def test_fake_upload_and_signed_policy_reauthorizes_expiry_and_owner(db_engine, monkeypatch):
    from backend.services import statement_service as service
    from backend.finance import download_policy
    from backend.models.models import StatementDocument, User
    fake = MemoryStorage()
    monkeypatch.setattr(service, 'configured_storage', lambda: fake)
    cipher = FieldCipher({'test': Fernet.generate_key()}, 'test')
    with Session(db_engine) as db:
        owner, account = setup(db)
        other = signup(db, 'other')
        job = service.upload(db, owner.id, account.id, load())
        document_id = job.document_id
        token = download_policy.issue(db, owner.id, document_id, cipher)
        assert download_policy.read(db, owner.id, document_id, token, cipher) == load()
        for who, doc, value in [(other.id, document_id, token), (owner.id, str(uuid4()), token),
                                (owner.id, document_id, token + 'x')]:
            with pytest.raises(HTTPException) as error:
                download_policy.read(db, who, doc, value, cipher)
            assert error.value.status_code == 404
        expired = cipher.seal(owner.id, 'source-download', {'document_id': document_id, 'expires': 0})
        with pytest.raises(HTTPException):
            download_policy.read(db, owner.id, document_id, expired, cipher)
        document = db.get(StatementDocument, document_id)
        document.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
        with pytest.raises(HTTPException) as error:
            download_policy.read(db, owner.id, document_id, token, cipher)
        assert error.value.status_code == 410
        owner.is_active = False
        db.commit()
        with pytest.raises(HTTPException) as error:
            download_policy.read(db, owner.id, document_id, token, cipher)
        assert error.value.status_code == 404
        assert not fake.exists(other.id, document_id)
        fake.purge_owner(owner.id)
        assert not fake.exists(owner.id, document_id)


def test_concurrent_claim_single_winner_and_stale_failure_denied(db_engine):
    with Session(db_engine) as db:
        owner = signup(db)
        row = queue.enqueue(db, owner.id, 'race', 'synthetic')
        db.commit()
        identity = row.id
    barrier = Barrier(4)
    def claim(_):
        with Session(db_engine) as db:
            barrier.wait(timeout=20)
            return queue.claim(db)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(claim, range(4)))
    winners = [result for result in results if result]
    assert len(winners) == 1
    with Session(db_engine) as db:
        assert not queue.fail(db, identity, winners[0][1] - 1)
        assert db.get(WorkItem, identity).state == 'running'


def test_retry_limit_backoff_and_restart_checkpoint(db_engine, monkeypatch):
    from backend.services import statement_service as service
    from agents.monthly_finance_graph import run_claimed
    with Session(db_engine) as db:
        owner, account = setup(db)
        job = service.upload(db, owner.id, account.id, load())
        identity, work_id = job.id, job.work_id
    def crash(*args, **kwargs):
        raise RuntimeError('synthetic crash')
    monkeypatch.setattr(statements, 'run_claimed', crash)
    for attempt in range(1, queue.MAX_ATTEMPTS + 1):
        with Session(db_engine) as db:
            with pytest.raises(RuntimeError):
                statements.run_once(db)
            work = db.get(WorkItem, work_id)
            assert work.attempts == attempt
            assert work.state == ('dead_letter' if attempt == queue.MAX_ATTEMPTS else 'queued')
            assert queue.claim(db, kind='statement') is None
            work.available_at = utcnow() - timedelta(seconds=1)
            db.commit()
    with Session(db_engine) as db:
        assert queue.claim(db, kind='statement') is None
        assert db.query(StatementRow).count() == 0
        # Independent job: commit DB checkpoint, lose graph return, restart worker.
        other = signup(db, 'restart')
        from backend.schemas.statements import AccountCreate
        account = service.create_account(db, other.id, AccountCreate(label='Restart', token='SYNTH_A'))
        job = service.upload(db, other.id, account.id, load())
        claim = queue.claim(db, kind='statement')
        service.process_claimed(db, *claim)
        row_count = db.query(StatementRow).count()
        work = db.get(WorkItem, claim[0])
        work.state = 'running'
        work.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
    with Session(db_engine) as db:
        state = run_claimed(db, *queue.claim(db, kind='statement'))
        assert state['state'] == 'needs_review'
        assert db.query(StatementRow).count() == row_count == 2


def test_injected_scanner_exception_quarantines_through_graph(db_engine):
    from backend.services import statement_service as service
    class Broken:
        def scan(self, content, *, timeout_seconds):
            raise RuntimeError('synthetic confidential marker')
    with Session(db_engine) as db:
        owner, account = setup(db)
        job = service.upload(db, owner.id, account.id, load())
        assert statements.run_once(db, scanner=Broken())
        db.refresh(job)
        assert job.state == 'quarantined' and job.error_code == 'scanner_unavailable'
        assert db.query(StatementRow).count() == 0


def test_atomic_global_budget_race_and_missing_bounds_fail_closed(db_engine, monkeypatch):
    from backend.core.config import config
    from backend.core.limits import reserve_model_attempt
    from backend.models.models import OperationalCounter, QuotaUsage
    monkeypatch.setattr(config, 'MODEL_DAILY_COST_PAISE', 100)
    monkeypatch.setattr(config, 'GLOBAL_MODEL_DAILY_COST_PAISE', 10)
    monkeypatch.setattr(config, 'MODEL_DAILY_TOKEN_LIMIT', 100)
    with Session(db_engine) as db:
        owners = [signup(db, 'budget-one').id, signup(db, 'budget-two').id]
    barrier = Barrier(2)
    def reserve(owner):
        with Session(db_engine) as db:
            barrier.wait(timeout=20)
            try:
                reserve_model_attempt(db, owner, 5, 10)
                db.commit()
                return True
            except HTTPException as exc:
                db.rollback()
                assert exc.status_code == 429 and exc.headers['Retry-After'] == '86400'
                return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(reserve, owners)) == [False, True]
    with Session(db_engine) as db:
        assert db.query(OperationalCounter).filter_by(key='model_cost_paise').one().used == 10
        assert sum(q.used for q in db.query(QuotaUsage).filter_by(resource='model_cost_paise')) == 10
        for tokens, cost in [(None, 1), (1, None), (True, 1), (1, 0)]:
            with pytest.raises(ValueError):
                reserve_model_attempt(db, owners[0], tokens, cost)
        monkeypatch.setattr(config, 'GLOBAL_MODEL_DAILY_COST_PAISE', None)
        with pytest.raises(ValueError):
            reserve_model_attempt(db, owners[0], 1, 1)
