"""Pilot launch switches: sign-up end date and statement import in production."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet

from backend.core.config import ConfigError, config

ACCOUNT = {"email": "late@example.com", "full_name": "Late Person",
           "password": "Quite-long-pass-77", "adult_confirmed": True}
IST = timezone(timedelta(hours=5, minutes=30))


def test_signup_closes_after_the_configured_date(client, monkeypatch):
    yesterday = (datetime.now(IST).date() - timedelta(days=1)).isoformat()
    monkeypatch.setattr(config, "PILOT_SIGNUP_CLOSES_AFTER", yesterday)
    refused = client.post("/auth/signup", json=ACCOUNT)
    assert refused.status_code == 403
    assert "pilot has ended" in refused.text and "sign-ups closed after" in refused.text


def test_signup_still_open_on_the_last_day(client, monkeypatch):
    monkeypatch.setattr(config, "PILOT_SIGNUP_CLOSES_AFTER", datetime.now(IST).date().isoformat())
    assert client.post("/auth/signup", json=ACCOUNT).status_code in (200, 201)


def test_existing_users_can_still_sign_in_after_the_end_date(client, monkeypatch):
    assert client.post("/auth/signup", json=ACCOUNT).status_code in (200, 201)
    monkeypatch.setattr(config, "PILOT_SIGNUP_CLOSES_AFTER", "2020-01-01")
    login = client.post("/auth/login", json={"email": ACCOUNT["email"], "password": ACCOUNT["password"]})
    assert login.status_code == 200


def test_end_date_default_is_the_march_2027_deploy_value():
    import yaml
    from pathlib import Path
    blueprint = yaml.safe_load((Path(__file__).resolve().parents[2] / "render.yaml").read_text(encoding="utf-8"))
    env = {e["key"]: e for e in blueprint["services"][0]["envVars"]}
    assert env["PILOT_SIGNUP_CLOSES_AFTER"]["value"] == "2027-03-31"
    assert date.fromisoformat(env["PILOT_SIGNUP_CLOSES_AFTER"]["value"]).year == 2027
    assert env["STATEMENT_IMPORT_ENABLED"]["value"] == "true" and env["SOURCE_RETENTION_DAYS"]["value"] == "30"


def test_bad_end_date_refuses_to_start(monkeypatch):
    monkeypatch.setattr(config, "PILOT_SIGNUP_CLOSES_AFTER", "31/03/2027")
    with pytest.raises(ConfigError):
        config.validate()


def _production(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "SECRET_KEY", "x" * 64)
    monkeypatch.setattr(config, "CORS_ORIGINS", ["https://example.com"])
    monkeypatch.setattr(config, "DATABASE_URL", "postgresql+psycopg://u:p@h/d")
    monkeypatch.setattr(config, "STATEMENT_IMPORT_ENABLED", True)
    monkeypatch.setattr(config, "PRIVATE_STORAGE_ROOT", str(tmp_path / "private"))
    monkeypatch.setattr(config, "STORAGE_ACTIVE_KEY", "k1")
    monkeypatch.setattr(config, "STORAGE_KEYS_JSON", json.dumps({"k1": Fernet.generate_key().decode()}))


def test_production_import_needs_storage_keys_and_short_retention(monkeypatch, tmp_path):
    _production(monkeypatch, tmp_path)
    config.validate()
    assert config.statement_import_active
    monkeypatch.setattr(config, "SOURCE_RETENTION_DAYS", 31)
    with pytest.raises(ConfigError):
        config.validate()
    monkeypatch.setattr(config, "SOURCE_RETENTION_DAYS", 30)
    monkeypatch.setattr(config, "STORAGE_KEYS_JSON", "{}")
    with pytest.raises(ConfigError):
        config.validate()


def test_production_import_is_off_unless_switched_on(monkeypatch, tmp_path):
    _production(monkeypatch, tmp_path)
    monkeypatch.setattr(config, "STATEMENT_IMPORT_ENABLED", False)
    monkeypatch.setattr(config, "SYNTHETIC_STATEMENTS_ENABLED", True)   # old sandbox switch never works in production
    assert not config.statement_import_active


def test_production_upload_accepts_csv_only_and_enforces_size(client, monkeypatch, tmp_path):
    _production(monkeypatch, tmp_path)
    monkeypatch.setattr(config, "PILOT_PREVIEW_FEATURES", False)   # PDFs are refused as before when the preview is off
    token = client.post("/auth/signup", json=ACCOUNT).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    assert client.get("/statement-formats", headers=headers).json()["enabled"] is True
    acct = client.post("/statement-accounts", headers=headers,
                       json={"label": "Main", "token": "ACC_ONE", "account_type": "synthetic_debit"}).json()
    url = f"/statement-accounts/{acct['id']}/uploads"
    assert client.post(url, headers={**headers, "Content-Type": "application/pdf"}, content=b"%PDF-1").status_code == 415
    assert client.post(url, headers={**headers, "Content-Type": "image/png"}, content=b"x").status_code == 415
    assert client.post(url, headers={**headers, "Content-Type": "application/zip"}, content=b"PK").status_code == 415
    monkeypatch.setattr(config, "STATEMENT_MAX_BYTES", 10)
    assert client.post(url, headers={**headers, "Content-Type": "text/csv"}, content=b"a" * 11).status_code == 413
