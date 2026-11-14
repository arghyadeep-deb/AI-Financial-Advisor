"""Exercise the real child, and failure at the worker publication boundary."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from backend.core.config import config
from backend.models.models import LedgerEntry, StatementImport, StatementRow
from backend.services import statement_service
from backend.workers import parser_runtime, queue
from tests.test_stage_c_statements import load, setup, synthetic_config  # noqa: F401


def test_real_child_denies_network_processes_and_enforces_limits():
    root = Path(__file__).resolve().parents[1]
    script = """
import json, socket, subprocess, sys
sys.path.insert(0, sys.argv[1])
from backend.workers.parser_process import restrict_runtime
job = restrict_runtime()
denied = []
for operation in (lambda: socket.socket(), lambda: subprocess.run([sys.executable, '-V'])):
    try: operation()
    except PermissionError: denied.append(True)
try:
    oversized = bytearray(512 * 1024 * 1024)
except MemoryError:
    denied.append(True)
print(json.dumps(denied))
"""
    result = subprocess.run([sys.executable, '-I', '-c', script, str(root)],
                            capture_output=True, timeout=15, check=True)
    assert json.loads(result.stdout) == [True, True, True]


@pytest.mark.parametrize('failure', ['scanner', 'malware', 'archive', 'rows', 'bytes', 'timeout'])
def test_rejected_runtime_cannot_stage_or_publish(db_engine, monkeypatch, failure):
    with Session(db_engine) as db:
        owner, account = setup(db)
        content = {'malware': b'EICAR synthetic', 'archive': b'PK\x03\x04compressed bomb'}.get(failure, load())
        job = statement_service.upload(db, owner.id, account.id, content)
        if failure == 'rows':
            monkeypatch.setattr(config, 'STATEMENT_MAX_ROWS', 1)
        if failure == 'bytes':
            monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', 1)
        if failure == 'timeout':
            monkeypatch.setattr(config, 'STATEMENT_TIMEOUT_SECONDS', 0.001)
        claimed = queue.claim(db, kind='statement')
        statement_service.process_claimed(db, *claimed, scanner_available=failure != 'scanner')
        db.expire_all()
        row = db.get(StatementImport, job.id)
        assert row.state == 'quarantined'
        assert row.error_code == {'scanner': 'scanner_unavailable', 'malware': 'quarantined_scan',
            'archive': 'unsupported_archive', 'rows': 'row_limit', 'bytes': 'file_too_large',
            'timeout': 'parser_timeout'}[failure]
        assert row.business_commit_id is None
        assert db.query(StatementRow).count() == db.query(LedgerEntry).count() == 0


def test_child_still_parses_exact_fixture():
    result = parser_runtime.extract(load())
    assert result['ok'], result
    assert [r['amount_paise'] for r in result['parsed']['rows']] == [4500000, -5500000]
