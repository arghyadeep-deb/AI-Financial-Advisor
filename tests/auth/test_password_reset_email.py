"""Forgot password end to end with a local fake mail catcher (no network, no real key).

Request a reset, read the captured email, follow its link, set a new password, then check that the
old password, the used link and every old session (access token and stay-signed-in cookie) fail.
"""
import hashlib
import json
import re
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from cryptography.fernet import Fernet

from backend.core import auth as authlib
from backend.core.config import config
from backend.models.models import MailMessage, PasswordResetToken, User
from backend.services import auth_service
from backend.services import mail_service as mail

PW = "Original-fictional-pass-1"
NEW_PW = "Brand-new-fictional-pass-2"
BASE = "https://advisor.example.test"
GENERIC = {"message": "If an account exists for that address, recovery instructions have been issued."}
RESUME = {"X-Advisor-Resume": "1"}
LINK = re.compile(r"https?://\S+/#/reset\?token=[A-Za-z0-9_-]+")


@pytest.fixture(autouse=True)
def fake_mail(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MAIL_PROVIDER", "fake")
    monkeypatch.setattr(config, "MAIL_LIVE_ENABLED", False)
    monkeypatch.setattr(config, "RESEND_API_KEY", "")
    monkeypatch.setattr(config, "MAIL_FROM", "advisor@example.com")
    monkeypatch.setattr(config, "MAIL_DAILY_LIMIT", 100)
    monkeypatch.setattr(config, "PUBLIC_APP_URL", BASE)
    monkeypatch.setattr(config, "PRIVATE_STORAGE_ROOT", str(tmp_path / "private"))
    monkeypatch.setattr(config, "STORAGE_KEYS_JSON", json.dumps({"test": Fernet.generate_key().decode()}))
    monkeypatch.setattr(config, "STORAGE_ACTIVE_KEY", "test")
    # The real default delivery (queue an email), not the older tests' injection seam.
    monkeypatch.setattr(auth_service, "recovery_delivery", auth_service._default_delivery)
    mail.fake_messages.clear()
    mail.fake_rendered.clear()
    yield
    mail.fake_messages.clear()
    mail.fake_rendered.clear()


def _signup(client, email=None):
    email = email or f"r-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/auth/signup", json={"adult_confirmed": True, "email": email, "full_name": "Reset R", "password": PW})
    assert r.status_code == 200, r.text
    return email, r.json()["access_token"]


def _deliver(client):
    """What the in-process mail loop does on the server: send everything waiting in the outbox."""
    return mail.deliver_pending(client.session_factory, 50)


def _inbox(to):
    return [(subject, body) for (addr, subject, body) in mail.fake_rendered.values() if addr == to]


def _link_from_inbox(to):
    mails = _inbox(to)
    assert len(mails) == 1, mails
    subject, body = mails[0]
    assert subject == "Reset your Advisor password"
    found = LINK.findall(body)
    assert len(found) == 1, body
    return found[0], body


def _token(link):
    parts = urlsplit(link)
    assert parts.fragment.startswith("/reset?")
    return parse_qs(parts.fragment.split("?", 1)[1])["token"][0]


def _profile_status(client, token):
    return client.get("/profile/me", headers={"Authorization": f"Bearer {token}"}).status_code


def test_reset_by_email_link_end_to_end(client):
    email, first_token = _signup(client)
    old_cookie = client.cookies.get(authlib.RESUME_COOKIE)
    assert old_cookie
    second_token = client.post("/auth/login", json={"email": email, "password": PW}).json()["access_token"]
    assert _profile_status(client, first_token) == 200 and _profile_status(client, second_token) == 200
    assert client.post("/auth/resume", headers=RESUME).json().get("access_token")   # cookie works before reset

    r = client.post("/auth/password-reset/request", json={"email": email})
    assert r.status_code == 202 and r.json() == GENERIC
    assert _deliver(client) == 1

    link, body = _link_from_inbox(email)
    assert link.startswith(BASE + "/#/reset?token=")
    assert "30 minutes" in body and "ignore this email" in body
    token = _token(link)

    with client.session_factory() as db:
        row = db.query(PasswordResetToken).one()
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()   # stored only as a hash
        assert token not in (row.token_hash or "")
        assert timedelta(minutes=29) < row.expires_at - row.created_at <= timedelta(minutes=30)
        msg = db.query(MailMessage).one()
        assert msg.state == "sent" and msg.payload is None                    # nothing left to read

    done = client.post("/auth/password-reset/confirm", json={"token": token, "new_password": NEW_PW})
    assert done.status_code == 200, done.text
    cleared = done.headers.get("set-cookie", "")
    assert cleared.startswith(authlib.RESUME_COOKIE + "=") and ("max-age=0" in cleared.lower() or "expires=" in cleared.lower())

    # Every old session is gone: both access tokens and the stay-signed-in cookie.
    assert _profile_status(client, first_token) == 401
    assert _profile_status(client, second_token) == 401
    client.cookies.clear()
    client.cookies.set(authlib.RESUME_COOKIE, old_cookie, path="/auth")
    assert client.post("/auth/resume", headers=RESUME).json() == {"resumed": False}
    client.cookies.clear()

    # Old password fails, new one works, the link cannot be used twice.
    assert client.post("/auth/login", json={"email": email, "password": PW}).status_code == 401
    fresh = client.post("/auth/login", json={"email": email, "password": NEW_PW})
    assert fresh.status_code == 200 and _profile_status(client, fresh.json()["access_token"]) == 200
    reuse = client.post("/auth/password-reset/confirm", json={"token": token, "new_password": "Another-fictional-pass-3"})
    assert reuse.status_code == 400
    assert client.post("/auth/login", json={"email": email, "password": "Another-fictional-pass-3"}).status_code == 401


def test_unknown_email_gets_the_same_answer_and_no_mail(client):
    email, _ = _signup(client)
    known = client.post("/auth/password-reset/request", json={"email": email})
    unknown = client.post("/auth/password-reset/request", json={"email": "nobody-here@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json() == GENERIC
    assert set(known.headers) == set(unknown.headers)
    _deliver(client)
    assert len(_inbox(email)) == 1 and not _inbox("nobody-here@example.com")
    with client.session_factory() as db:
        assert db.query(PasswordResetToken).count() == 1


def test_expired_token_is_refused_and_password_unchanged(client):
    email, _ = _signup(client)
    client.post("/auth/password-reset/request", json={"email": email})
    _deliver(client)
    token = _token(_link_from_inbox(email)[0])
    with client.session_factory() as db:
        row = db.query(PasswordResetToken).one()
        row.expires_at = row.created_at - timedelta(seconds=1)
        db.commit()
    r = client.post("/auth/password-reset/confirm", json={"token": token, "new_password": NEW_PW})
    assert r.status_code == 400 and r.json()["detail"] == "Invalid or expired recovery token."
    assert client.post("/auth/login", json={"email": email, "password": PW}).status_code == 200


def test_expired_reset_mail_is_not_sent_late(client):
    email, _ = _signup(client)
    client.post("/auth/password-reset/request", json={"email": email})
    with client.session_factory() as db:
        row = db.query(PasswordResetToken).one()
        row.expires_at = row.created_at - timedelta(seconds=1)
        db.commit()
    _deliver(client)
    assert not _inbox(email)


@pytest.mark.parametrize("token", ["", "x", "A" * 43, "not a token at all", authlib.new_recovery_token()])
def test_wrong_token_is_refused(client, token):
    email, _ = _signup(client)
    client.post("/auth/password-reset/request", json={"email": email})
    r = client.post("/auth/password-reset/confirm", json={"token": token, "new_password": NEW_PW})
    assert r.status_code in (400, 422)
    assert client.post("/auth/login", json={"email": email, "password": PW}).status_code == 200


def test_password_rules_still_apply_and_a_refused_password_keeps_the_link(client):
    email, _ = _signup(client)
    client.post("/auth/password-reset/request", json={"email": email})
    _deliver(client)
    token = _token(_link_from_inbox(email)[0])
    for weak in ("short", "password123", email):
        assert client.post("/auth/password-reset/confirm", json={"token": token, "new_password": weak}).status_code == 422
    assert client.post("/auth/password-reset/confirm", json={"token": token, "new_password": NEW_PW}).status_code == 200


def test_rate_limited_per_email_without_changing_the_answer(client):
    email, _ = _signup(client)
    answers = [client.post("/auth/password-reset/request", json={"email": email}) for _ in range(config.LOGIN_MAX_FAILURES + 3)]
    assert {a.status_code for a in answers} == {202} and all(a.json() == GENERIC for a in answers)
    _deliver(client)
    assert len(_inbox(email)) == config.LOGIN_MAX_FAILURES
    with client.session_factory() as db:
        assert db.query(PasswordResetToken).count() == config.LOGIN_MAX_FAILURES


def test_rate_limited_per_ip(client, monkeypatch):
    monkeypatch.setattr(config, "AUTH_IP_RESET_LIMIT", 3)
    codes = [client.post("/auth/password-reset/request", json={"email": f"ip{i}@example.com"}).status_code for i in range(5)]
    assert codes == [202, 202, 202, 429, 429]


def test_link_uses_the_configured_address_never_the_host_header(client):
    email, _ = _signup(client)
    r = client.post("/auth/password-reset/request", json={"email": email},
                    headers={"Host": "evil.example", "X-Forwarded-Host": "evil.example"})
    assert r.status_code == 202
    _deliver(client)
    link, body = _link_from_inbox(email)
    assert link.startswith(BASE + "/") and "evil.example" not in body


def test_link_address_setting(monkeypatch):
    monkeypatch.setattr(config, "PUBLIC_APP_URL", "")
    monkeypatch.setattr(config, "FRONTEND_URL", "http://localhost:8000/")
    assert config.reset_link_base() == "http://localhost:8000"
    monkeypatch.setattr(config, "PUBLIC_APP_URL", "https://advisor.example.test/")
    assert config.reset_link_base() == "https://advisor.example.test"
    for bad in ("javascript:alert(1)", "https://a.example/x?y=1", "https://a.example/#/x", "ftp://a.example"):
        monkeypatch.setattr(config, "PUBLIC_APP_URL", bad)
        with pytest.raises(ValueError):
            config.reset_link_base()
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "PUBLIC_APP_URL", "http://advisor.example.test")
    with pytest.raises(ValueError):
        config.reset_link_base()


def test_status_says_whether_reset_email_is_on(client, monkeypatch):
    off = client.get("/auth/password-reset/status").json()
    assert off["email_enabled"] is False and off["expires_minutes"] == 30
    monkeypatch.setattr(config, "MAIL_PROVIDER", "resend")
    monkeypatch.setattr(config, "MAIL_LIVE_ENABLED", True)
    monkeypatch.setattr(config, "RESEND_API_KEY", "synthetic-not-a-real-key")
    assert client.get("/auth/password-reset/status").json()["email_enabled"] is True


def test_production_with_mail_off_issues_no_token(client, monkeypatch):
    email, _ = _signup(client)
    monkeypatch.setattr(config, "APP_ENV", "production")
    r = client.post("/auth/password-reset/request", json={"email": email})
    assert r.status_code == 202 and r.json() == GENERIC
    with client.session_factory() as db:
        assert db.query(PasswordResetToken).count() == 0 and db.query(MailMessage).count() == 0


def test_live_mail_is_sent_right_after_the_request_with_the_link(client, monkeypatch):
    """With a key set, the email goes out from the web process itself (no worker). HTTP is mocked."""
    monkeypatch.setattr(config, "MAIL_PROVIDER", "resend")
    monkeypatch.setattr(config, "MAIL_LIVE_ENABLED", True)
    monkeypatch.setattr(config, "RESEND_API_KEY", "synthetic-not-a-real-key")
    calls = []

    def post(self, url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"id": "synthetic"})
    monkeypatch.setattr(httpx.Client, "post", post)
    email, _ = _signup(client)
    assert client.post("/auth/password-reset/request", json={"email": email}).status_code == 202
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://api.resend.com/emails"
    assert kwargs["json"]["to"] == [email] and kwargs["json"]["from"] == "advisor@example.com"
    link = LINK.findall(kwargs["json"]["text"])[0]
    assert link.startswith(BASE + "/#/reset?token=")
    assert client.post("/auth/password-reset/confirm", json={"token": _token(link), "new_password": NEW_PW}).status_code == 200
    # Unknown address: same answer, nothing sent.
    assert client.post("/auth/password-reset/request", json={"email": "nobody-here@example.com"}).json() == GENERIC
    assert len(calls) == 1


def test_background_loop_sends_mail_only_when_live(monkeypatch):
    from backend.core import background
    from backend.workers import notifications, operations
    monkeypatch.setattr(operations, "run_once", lambda *a, **k: {})
    monkeypatch.setattr(notifications, "run_once", lambda *a, **k: 0)
    monkeypatch.setattr(config, "STATEMENT_IMPORT_ENABLED", False)
    seen = []
    monkeypatch.setattr(mail, "deliver_pending", lambda factory, limit=5: seen.append(limit) or 0)

    assert "mail" not in background.tick() and seen == []          # MAIL_LIVE_ENABLED=false: does nothing

    monkeypatch.setattr(config, "MAIL_PROVIDER", "resend")
    monkeypatch.setattr(config, "MAIL_LIVE_ENABLED", True)
    monkeypatch.setattr(config, "RESEND_API_KEY", "synthetic-not-a-real-key")
    assert background.tick()["mail"] == 0 and seen == [background.MAIL_PER_TICK]

    monkeypatch.setattr(config, "MAIL_LIVE_ENABLED", False)          # switched off again
    seen.clear()
    assert "mail" not in background.tick() and seen == []


def test_tokens_and_addresses_stay_out_of_logs(client, caplog):
    email, _ = _signup(client)
    client.post("/auth/password-reset/request", json={"email": email})
    _deliver(client)
    token = _token(_link_from_inbox(email)[0])
    assert token not in caplog.text and email not in caplog.text
    with client.session_factory() as db:
        assert db.query(User).filter_by(email=email).one().hashed_password != PW
