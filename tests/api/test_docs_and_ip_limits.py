"""API docs are off in production-like environments; the auth endpoints have a per-IP limit."""
import hashlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core.config import config
from backend.main import docs_urls

PW = "Correct-Horse-9"


@pytest.mark.parametrize("production_like,expected", [(True, 404), (False, 200)])
def test_docs_and_schema_only_outside_production(production_like, expected):
    app = FastAPI(**docs_urls(production_like))
    c = TestClient(app)
    assert [c.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [expected] * 3


def test_default_app_matches_environment():
    from backend.main import app
    assert (app.docs_url is None) == config.is_production_like


def test_login_per_ip_limit_returns_429_with_retry_after(client, monkeypatch):
    monkeypatch.setattr(config, "AUTH_IP_LOGIN_LIMIT", 3)
    body = {"email": "ip-test@example.com", "password": "wrong-password-1"}
    assert [client.post("/auth/login", json=body | {"email": f"u{i}@example.com"}).status_code
            for i in range(3)] == [401, 401, 401]
    blocked = client.post("/auth/login", json=body | {"email": "u9@example.com"})
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0


def test_signup_and_reset_have_their_own_ip_limits(client, monkeypatch):
    monkeypatch.setattr(config, "AUTH_IP_RESET_LIMIT", 2)
    monkeypatch.setattr(config, "AUTH_IP_SIGNUP_LIMIT", 2)
    codes = [client.post("/auth/password-reset/request", json={"email": f"r{i}@example.com"}).status_code for i in range(3)]
    assert codes == [202, 202, 429]
    codes = [client.post("/auth/signup", json={"adult_confirmed": True, "email": f"s{i}@example.com", "full_name": "S S", "password": PW}).status_code
             for i in range(3)]
    assert codes == [200, 200, 429]
    # buckets are independent: login is still open
    assert client.post("/auth/login", json={"email": "x@example.com", "password": "wrong-password-1"}).status_code == 401


def test_forwarded_header_cannot_evade_and_raw_ip_is_not_stored(client, monkeypatch):
    from backend.models.models import LoginThrottle
    monkeypatch.setattr(config, "AUTH_IP_LOGIN_LIMIT", 1)
    body = {"email": "a@example.com", "password": "wrong-password-1"}
    assert client.post("/auth/login", json=body, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 401
    assert client.post("/auth/login", json=body, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429
    with client.session_factory() as db:
        keys = [r.key for r in db.query(LoginThrottle).all()]
    assert all("testclient" not in k and "1.1.1.1" not in k for k in keys)
    assert hashlib.sha256(b"x").hexdigest() not in keys  # keys are digests, not readable
