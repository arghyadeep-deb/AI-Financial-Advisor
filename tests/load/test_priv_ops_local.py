"""Local observations, never a ratification of production capacity targets."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
import platform
from threading import Barrier
import time

from sqlalchemy.orm import Session

from backend.models.models import LedgerEntry, StatementDocument, StatementImport
from backend.schemas.statements import ReportCreate
from backend.services import monthly_report_service as reports, statement_service
from backend.workers import queue
from tests.test_stage_b import signup
from tests.test_stage_c_statements import imported, load, publish, setup, synthetic_config  # noqa: F401


def observation(name, durations, workers, content):
    values = sorted(durations)
    result = {'experiment': name, 'samples': len(values), 'concurrency': workers,
        'p95_seconds': round(values[math.ceil(.95 * len(values)) - 1], 6),
        'maximum_seconds': round(max(values), 6), 'fixture_sha256': hashlib.sha256(content).hexdigest(),
        'platform': platform.platform(), 'processor': platform.processor(),
        'logical_cpus': os.cpu_count(), 'python': platform.python_version(),
        'database': 'isolated SQLite', 'target_status': 'proposed_not_ratified'}
    print('\nPRIV_OPS_LOAD ' + json.dumps(result, sort_keys=True))


def test_25_concurrent_owned_report_reads(db_engine, capsys):
    with Session(db_engine) as db:
        owner, account = setup(db)
        job = imported(db, owner, account)
        publish(db, owner, job)
        row = reports.create(db, owner.id, ReportCreate(month='2026-01', account_ids=[account.id],
                             expected_vector=reports.vector(db, owner.id)))
        owner_id, report_id = owner.id, row['id']
        other = signup(db, 'load-other').id
    barrier = Barrier(25)

    def read(_):
        with Session(db_engine) as db:
            barrier.wait(timeout=30)
            start = time.perf_counter()
            data = reports.read(db, owner_id, report_id)
            elapsed = time.perf_counter() - start
            assert not data['stale']
            # Each reader independently verifies ownership denial too.
            from fastapi import HTTPException
            try:
                reports.read(db, other, report_id)
            except HTTPException as exc:
                assert exc.status_code == 404
            else:
                raise AssertionError('cross-owner report read')
            return elapsed
    with ThreadPoolExecutor(max_workers=25) as pool:
        durations = list(pool.map(read, range(25)))
    with capsys.disabled():
        observation('owned_report_service_reads', durations, 25, load())


def test_five_same_account_imports_preserve_dedupe_and_exact_totals(db_engine, capsys):
    with Session(db_engine) as db:
        owner, account = setup(db)
        owner_id, account_id = owner.id, account.id
    barrier = Barrier(5)

    def upload(_):
        with Session(db_engine) as db:
            barrier.wait(timeout=30)
            start = time.perf_counter()
            result = statement_service.upload(db, owner_id, account_id, load())
            return result.id, time.perf_counter() - start
    with ThreadPoolExecutor(max_workers=5) as pool:
        outcomes = list(pool.map(upload, range(5)))
    assert len({identity for identity, _ in outcomes}) == 1
    with Session(db_engine) as db:
        assert db.query(StatementDocument).count() == db.query(StatementImport).count() == 1
        statement_service.process_claimed(db, *queue.claim(db, kind='statement'))
        job = db.get(StatementImport, outcomes[0][0])
        from backend.models.models import User
        publish(db, db.get(User, owner_id), job)
        amounts = sorted(e.amount_paise for e in db.query(LedgerEntry))
        assert amounts == [-5500000, 4500000] and sum(amounts) == -1000000
    with capsys.disabled():
        observation('same_account_duplicate_uploads', [elapsed for _, elapsed in outcomes], 5, load())
