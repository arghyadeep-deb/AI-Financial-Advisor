"""W5 local operations checks. Fictional data, loopback only, no network, no containers.

Retention values below are PROPOSED defaults for fictional local tests, not approved
real-data promises. Nothing here claims a container or OS sandbox was exercised.
"""
import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI, Request
from sqlalchemy.orm import Session

from backend.core.config import config
from backend.finance.storage import configured_storage
from backend.models.models import LoginThrottle, PrivacyRequest, utcnow
from tests.test_stage_c_platform import auth
from tests.test_stage_c_statements import synthetic_config  # noqa: F401  (autouse: private storage + keys)

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = 'Fictional-safe-pass-987'


def run_config(env):
    """Evaluate the real Config in a clean interpreter with the given environment."""
    code = ("import sys; sys.path.insert(0, r'" + str(ROOT) + "'); import json; from backend.core.config import config; config.validate();"
            "print(json.dumps([config.SOURCE_RETENTION_DAYS, config.EXPORT_TTL_SECONDS, config.BACKUP_RETENTION_DAYS]))")
    base = {k: v for k, v in os.environ.items() if k.startswith(('SYSTEMROOT', 'PATH', 'TEMP', 'TMP'))}
    base.update(APP_ENV='development', SECRET_KEY='', **env)
    return subprocess.run([sys.executable, '-I', '-c', code], cwd=ROOT, env=base, capture_output=True, text=True,
                          timeout=60)


# ---- retention configuration ---------------------------------------------------------------------------------------
def test_retention_values_are_configurable_and_default_to_labelled_proposals():
    default = run_config({})
    assert default.returncode == 0, default.stderr[-400:]
    assert json.loads(default.stdout.strip().splitlines()[-1]) == [30, 300, 30]  # PROPOSED, not approved
    custom = run_config({'SOURCE_RETENTION_DAYS': '7', 'EXPORT_TTL_SECONDS': '60', 'BACKUP_RETENTION_DAYS': '14'})
    assert custom.returncode == 0, custom.stderr[-400:]
    assert json.loads(custom.stdout.strip().splitlines()[-1]) == [7, 60, 14]


@pytest.mark.parametrize('name,value', [('SOURCE_RETENTION_DAYS', '0'), ('SOURCE_RETENTION_DAYS', '3651'),
                                        ('EXPORT_TTL_SECONDS', '0'), ('EXPORT_TTL_SECONDS', '3601'),
                                        ('BACKUP_RETENTION_DAYS', '0'), ('BACKUP_RETENTION_DAYS', '-5')])
def test_out_of_range_retention_values_refuse_to_start(name, value):
    result = run_config({name: value})
    assert result.returncode != 0 and 'Invalid retention or parser bounds' in result.stderr


def test_export_link_expiry_is_separate_from_export_file_deletion(client):
    """Expiry makes the link refuse (410) but leaves the bytes; deletion is a distinct sweep."""
    from backend.services.privacy.exports import expire
    headers = auth(client, 'w5-export@example.com')
    created = client.post('/privacy/exports', headers=headers, json={'password': PASSWORD})
    assert created.status_code == 201, created.text
    identity = created.json()['id']
    with client.session_factory() as db:
        row = db.get(PrivacyRequest, identity)
        path = configured_storage().path(row.user_id, row.storage_key)
        # A sweep must not delete a link that has not expired.
        assert expire(db) == 0 and path.exists()
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    # 1. link expiry: refused, yet the encrypted file still exists until the deletion sweep runs
    assert client.get(f'/privacy/exports/{identity}/download', headers=headers).status_code == 410
    assert client.get(f'/privacy/requests/{identity}', headers=headers).json()['state'] == 'expired'
    assert path.exists()
    # 2. a held owner's expired file is not deleted by the sweep
    class Hold:
        def held_owners(self):
            return {row_owner}
    with client.session_factory() as db:
        row_owner = db.get(PrivacyRequest, identity).user_id
        assert expire(db, journal=Hold()) == 0 and path.exists()
        # 3. actual file deletion by the sweep; the metadata row is retained
        assert expire(db) == 1 and not path.exists()
        assert db.get(PrivacyRequest, identity) is not None
    assert client.get(f'/privacy/exports/{identity}/download', headers=headers).status_code == 410


def test_export_creation_failure_leaves_no_file_or_row(client, monkeypatch):
    headers = auth(client, 'w5-failure@example.com')
    storage = configured_storage()

    def explode(*args, **kwargs):
        raise OSError('injected disk failure')

    with monkeypatch.context() as patch:
        patch.setattr(type(storage), 'put', explode)
        try:
            failed = client.post('/privacy/exports', headers=headers, json={'password': PASSWORD})
            assert failed.status_code >= 500
        except OSError:
            pass
    with client.session_factory() as db:
        assert db.query(PrivacyRequest).count() == 0
    assert not list(Path(configured_storage().root).rglob('*.tmp'))


def test_backup_retention_prunes_only_old_named_backups(tmp_path):
    from deployment.recovery import prune_backups
    from backend.services.privacy.lifecycle import SuppressionJournal
    journal = SuppressionJournal(tmp_path / 'journal.db')
    now = time.time()
    old, fresh = tmp_path / 'backup-old.sqlite', tmp_path / 'backup-fresh.sqlite'
    other, restored = tmp_path / 'notes.txt', tmp_path / 'restored.sqlite'
    for path in (old, fresh, other, restored):
        path.write_bytes(b'fictional')
    for path in (old, other, restored, journal.path):
        os.utime(path, (now - 40 * 86400,) * 2)
    os.utime(fresh, (now - 29 * 86400,) * 2)
    assert prune_backups(tmp_path, 30, now=now, dry_run=True) == ['backup-old.sqlite'] and old.exists()
    assert prune_backups(tmp_path, 30, now=now, journal=journal) == ['backup-old.sqlite']
    assert not old.exists() and fresh.exists() and other.exists() and restored.exists() and journal.path.exists()
    assert prune_backups(tmp_path, int(config.BACKUP_RETENTION_DAYS), now=now + 2 * 86400) == ['backup-fresh.sqlite']
    for bad in (0, -1, 3651, '30', 1.5, True):
        with pytest.raises(ValueError):
            prune_backups(tmp_path, bad)
    with pytest.raises(ValueError):
        prune_backups(tmp_path / 'missing', 30)


# ---- forwarded headers are never trusted for per-IP limits ---------------------------------------------------------
SPOOFS = [{'X-Forwarded-For': '203.0.113.7'}, {'Forwarded': 'for=203.0.113.8;proto=https'},
          {'X-Real-IP': '203.0.113.9'}, {'X-Forwarded-For': '203.0.113.7, 10.0.0.1', 'X-Real-IP': '203.0.113.9',
                                          'Forwarded': 'for=203.0.113.8', 'X-Forwarded-Host': 'evil.example'}]


@pytest.mark.parametrize('spoof', SPOOFS)
def test_spoofed_forwarding_headers_cannot_evade_or_split_the_per_ip_limit(client, monkeypatch, spoof):
    monkeypatch.setattr(config, 'AUTH_IP_LOGIN_LIMIT', 2)
    body = {'email': 'w5-spoof@example.com', 'password': 'wrong-password-1'}
    assert client.post('/auth/login', json=body).status_code == 401           # direct connection counted
    assert client.post('/auth/login', json=body, headers=spoof).status_code == 401  # spoofed header, same bucket
    blocked = client.post('/auth/login', json=body, headers={'X-Real-IP': '198.51.100.1'})
    assert blocked.status_code == 429 and int(blocked.headers['Retry-After']) > 0
    with client.session_factory() as db:
        keys = ' '.join(row.key for row in db.query(LoginThrottle))
    for marker in ('203.0.113', '198.51.100', 'testclient', 'evil.example'):
        assert marker not in keys


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def observed_peer(proxy_headers):
    import uvicorn
    app = FastAPI()

    @app.get('/peer')
    def peer(request: Request):
        return {'host': request.client.host}

    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error',
                                           proxy_headers=proxy_headers))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 15
        while not server.started and time.time() < deadline:
            time.sleep(0.05)
        assert server.started
        request = urllib.request.Request(f'http://127.0.0.1:{port}/peer', headers={
            'X-Forwarded-For': '203.0.113.7', 'X-Real-IP': '203.0.113.9', 'Forwarded': 'for=203.0.113.8'})
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read())['host']
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_real_loopback_socket_shows_why_the_launch_command_disables_proxy_headers():
    """Uvicorn's default trusts X-Forwarded-For from 127.0.0.1; the shipped commands must switch that off."""
    assert observed_peer(proxy_headers=True) == '203.0.113.7'   # default behaviour is a spoofing hazard
    assert observed_peer(proxy_headers=False) == '127.0.0.1'    # what `--no-proxy-headers` gives


@pytest.mark.parametrize('name', ['Dockerfile', 'deployment/Dockerfile.local'])
def test_container_launch_commands_disable_proxy_headers_and_never_trust_wildcards(name):
    text = (ROOT / name).read_text()
    command = next(line for line in text.splitlines() if line.startswith('CMD ') and 'uvicorn' in line)
    assert '--no-proxy-headers' in command and '--forwarded-allow-ips' not in command
    assert 'FORWARDED_ALLOW_IPS' not in text


# ---- documented topology matches the compose files ------------------------------------------------------------------
def load_compose(name):
    return yaml.safe_load((ROOT / name).read_text())


@pytest.mark.parametrize('name', ['deployment/compose.local.yml', 'docker-compose.pilot.yml'])
def test_compose_publishes_only_loopback_and_no_proxy_trust_or_privilege(name):
    document = load_compose(name)
    for service, spec in document['services'].items():
        for port in spec.get('ports', []):
            assert str(port).startswith('127.0.0.1:'), (name, service, port)
        assert not spec.get('privileged') and spec.get('network_mode') != 'host'
        environment = spec.get('environment', {})
        assert 'FORWARDED_ALLOW_IPS' not in environment
    assert 'FORWARDED_ALLOW_IPS' not in (ROOT / name).read_text()


def test_local_compose_topology_matches_the_documented_one():
    document = load_compose('deployment/compose.local.yml')
    services = document['services']
    assert set(services) == {'migrate', 'app', 'worker', 'operations'}
    assert services['migrate']['network_mode'] == 'none' and services['worker']['network_mode'] == 'none' == services['operations']['network_mode']
    assert services['app']['ports'] == ['127.0.0.1:8000:8000'] and services['app']['networks'] == ['local']
    assert document['networks']['local'] == {'internal': True}
    assert set(document['volumes']) == {'pilot'}
    environment = document['x-local-environment']
    assert environment['MODEL_DAILY_COST_PAISE'] == '0' and environment['GLOBAL_MODEL_DAILY_COST_PAISE'] == '0'
    assert environment['MODEL_DAILY_TOKEN_LIMIT'] == '0' and environment['MAIL_LIVE_ENABLED'] == 'false'
    pilot = load_compose('docker-compose.pilot.yml')
    assert set(pilot['services']) == {'db', 'migrate', 'app', 'operations'} and 'ports' not in pilot['services']['db']
    assert set(pilot['volumes']) == {'dbdata', 'private', 'journal'}


# ---- parser isolation: what the policy file promises matches the runtime constants ----------------------------------
def test_parser_policy_states_the_os_sandbox_as_an_unmet_release_dependency():
    policy = json.loads((ROOT / 'deployment/parser-policy.json').read_text())
    assert policy['python_isolated_mode'] is True and policy['temporary_source_files'].startswith('none')
    assert 'reviewed OS isolation' in policy['release_blockers']
    assert 'OS egress isolation requires release review' in policy['network']
    from backend.workers import parser_runtime
    assert '-I' in Path(parser_runtime.__file__).read_text()


# ---- metadata-only monitoring ---------------------------------------------------------------------------------------
def test_logs_request_metadata_health_and_telemetry_carry_no_personal_or_financial_content(client, db_engine, caplog):
    from backend.core.telemetry import events
    from backend.observability import analytics, requests as request_metadata
    from backend.observability.health import readiness, snapshot
    marker, secret_query = 'zz-fictional-name-4417', 'zz-secret-query-9921'
    email = f'{marker}@example.com'
    caplog.set_level(logging.DEBUG)
    signup = client.post('/auth/signup', json={'adult_confirmed': True, 'email': email, 'full_name': 'Zz Fictional Marker', 'password': PASSWORD})
    assert signup.status_code == 200
    headers = {'Authorization': 'Bearer ' + signup.json()['access_token'], 'X-Request-ID': 'w5-req-1'}
    client.get(f'/profile?note={secret_query}', headers=headers)
    client.post('/auth/login', json={'email': email, 'password': 'wrong-password-1'})
    analytics.capture('profile_saved', {'surface': 'web', 'outcome': 'ok'})
    with Session(db_engine) as db:
        rendered = json.dumps([snapshot(db), readiness(db)], default=str)
    surfaces = {
        'logs': chr(10).join(r.getMessage() for r in caplog.records if not r.name.startswith(('httpx', 'httpcore'))), 'request_metadata': json.dumps(request_metadata.lookup('w5-req-1')),
        'health': rendered, 'telemetry': json.dumps(list(events), default=str),
        'analytics': json.dumps(list(analytics.captured)),
    }
    assert request_metadata.lookup('w5-req-1')['route'] == '/profile'
    assert set(request_metadata.lookup('w5-req-1')) == {'request_id', 'method', 'route', 'status', 'duration_ms'}
    for name, text in surfaces.items():
        for forbidden in (marker, secret_query, PASSWORD, 'Fictional Marker', signup.json()['access_token']):
            assert forbidden not in text, (name, forbidden)


def test_quota_exhaustion_is_429_with_retry_after_and_keeps_deterministic_reads(client, monkeypatch):
    monkeypatch.setattr(config, 'EXPORT_DAILY_LIMIT', 1)
    headers = auth(client, 'w5-quota@example.com')
    assert client.post('/privacy/exports', headers=headers, json={'password': PASSWORD}).status_code == 201
    limited = client.post('/privacy/exports', headers=headers, json={'password': PASSWORD})
    assert limited.status_code == 429 and 'Retry-After' in limited.headers
    assert client.get('/profile', headers=headers).status_code in (200, 404)    # reads unaffected
    assert config.MODEL_DAILY_COST_PAISE == 0 and config.GLOBAL_MODEL_DAILY_COST_PAISE == 0
