"""Free hosting: external Postgres options and operations inside the web process."""
import asyncio

import pytest

from backend.core import background, database
from backend.core.config import ConfigError, config

URL = "postgresql+psycopg://u:p@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"


def test_ssl_required_is_passed_to_the_driver(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_SSLMODE", "require")
    assert database.pg_connect_args(URL) == {"sslmode": "require"}


def test_local_postgres_gets_no_extra_options(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_SSLMODE", "")
    monkeypatch.setattr(config, "DATABASE_DISABLE_PREPARED_STATEMENTS", False)
    assert database.pg_connect_args("postgresql+psycopg://u:p@db:5432/advisor") == {}


@pytest.mark.parametrize("url,flag", [(URL.replace(":5432", ":6543"), False), (URL, True)])
def test_transaction_pooler_turns_prepared_statements_off(monkeypatch, url, flag):
    monkeypatch.setattr(config, "DATABASE_DISABLE_PREPARED_STATEMENTS", flag)
    assert database.pg_connect_args(url)["prepare_threshold"] is None


def test_engine_for_hosted_postgres_builds_with_these_options(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_SSLMODE", "require")
    engine = database.create_db_engine(URL.replace(":5432", ":6543"))
    assert engine.dialect.name == "postgresql"
    engine.dispose()


def test_bad_sslmode_and_missing_journal_are_refused(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_SSLMODE", "yes-please")
    with pytest.raises(ConfigError):
        config.validate()
    monkeypatch.setattr(config, "DATABASE_SSLMODE", "require")
    monkeypatch.setattr(config, "OPERATIONS_IN_PROCESS", True)
    monkeypatch.setattr(config, "SUPPRESSION_JOURNAL", "")
    with pytest.raises(ConfigError):
        config.validate()


def test_tick_runs_retention_and_notifications_and_survives_failure(monkeypatch):
    from backend.workers import notifications, operations
    monkeypatch.setattr(config, "STATEMENT_IMPORT_ENABLED", False)
    calls = []
    monkeypatch.setattr("backend.services.privacy.lifecycle.configured_journal", lambda: "journal")
    monkeypatch.setattr(operations, "run_once", lambda db, journal: calls.append(("ops", journal)) or {"ok": 1})
    monkeypatch.setattr(notifications, "run_once", lambda db: calls.append(("notify",)) or False)
    assert background.tick() == {"operations": {"ok": 1}, "notifications": False}
    assert calls == [("ops", "journal"), ("notify",)]

    def boom(db, journal):
        raise RuntimeError("database asleep")
    monkeypatch.setattr(operations, "run_once", boom)
    result = background.tick()                      # logged, not raised; notifications still ran
    assert "operations" not in result and result["notifications"] is False


def test_loop_ticks_repeatedly_and_stops_when_cancelled(monkeypatch):
    count = []
    monkeypatch.setattr(background, "tick", lambda: count.append(1))
    monkeypatch.setattr(config, "OPERATIONS_TICK_SECONDS", 0)

    async def go():
        task = asyncio.create_task(background.run_forever())
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(go())
    assert len(count) >= 2


def test_web_app_starts_the_loop_only_when_switched_on(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import app
    started = []

    async def fake_loop():
        started.append(1)
        await asyncio.sleep(3600)
    monkeypatch.setattr(background, "run_forever", fake_loop)
    with TestClient(app):
        pass
    assert started == []
    monkeypatch.setattr(config, "OPERATIONS_IN_PROCESS", True)
    monkeypatch.setattr(config, "SUPPRESSION_JOURNAL", str(tmp_path / "j.db"))
    with TestClient(app):
        pass
    assert started == [1]


def test_db_health_endpoint_is_free_of_user_data(client):
    response = client.get("/health/db")
    assert response.status_code == 200 and response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"


def test_db_health_endpoint_hides_failure_details(client, monkeypatch):
    import backend.core.database as database_module

    class Broken:
        def __enter__(self):
            raise RuntimeError("password=secret host=db.internal")

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(database_module, "SessionLocal", lambda: Broken())
    response = client.get("/health/db")
    assert response.status_code == 503 and response.json() == {"status": "unavailable"}


def test_keep_awake_workflow_skips_without_url_and_has_no_hardcoded_address():
    import yaml
    from pathlib import Path
    text = (Path(__file__).resolve().parents[2] / ".github/workflows/keep-awake.yml").read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    triggers = flow.get("on") or flow[True]
    assert "workflow_dispatch" in triggers and triggers["schedule"][0]["cron"].endswith("*/3 * *")
    assert "vars.APP_URL" in text and "skipping" in text and "onrender.com\n" not in text.replace("`", "")


def test_tick_reads_queued_statements_when_imports_are_on(monkeypatch):
    from backend.workers import notifications, operations, statements
    monkeypatch.setattr(config, "STATEMENT_IMPORT_ENABLED", True)
    monkeypatch.setattr("backend.services.privacy.lifecycle.configured_journal", lambda: "journal")
    monkeypatch.setattr(operations, "run_once", lambda db, journal: {"ok": 1})
    monkeypatch.setattr(notifications, "run_once", lambda db: False)
    queue = [True, True, False]
    monkeypatch.setattr(statements, "run_once", lambda db: queue.pop(0))
    assert background.tick()["statements"] == 2

    def boom(db):
        raise RuntimeError("bad file")
    monkeypatch.setattr(statements, "run_once", boom)
    result = background.tick()                      # logged, not raised; notifications still ran
    assert result["statements"] == 0 and result["notifications"] is False
