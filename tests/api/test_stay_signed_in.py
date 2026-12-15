"""Stay signed in across a page reload or a server restart (live check, 13 Dec 2026)."""
import uuid
from datetime import timedelta

from backend.core import auth as authlib
from backend.core.config import config

PW = "Correct-Horse-Battery-9"
H = {"X-Advisor-Resume": "1"}


def _signup(client):
    email = f"s-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/auth/signup", json={"adult_confirmed": True, "email": email, "full_name": "Stay S", "password": PW})
    assert r.status_code == 200, r.text
    return email, r


def test_sign_in_sets_an_httponly_strict_cookie_scoped_to_auth(client):
    _, r = _signup(client)
    cookie = r.headers["set-cookie"].lower()
    assert cookie.startswith(authlib.RESUME_COOKIE + "=")
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/auth" in cookie
    assert r.json()["access_token"] not in r.headers["set-cookie"]


def test_resume_gives_a_working_token_after_the_page_forgets_it(client):
    _signup(client)
    r = client.post("/auth/resume", headers=H)
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    assert client.get("/profile/status", headers={"Authorization": "Bearer " + tok}).status_code == 200


def _refused(r):
    # Not signed in is a normal answer on every page load, so it is 200 with no token, not an error status.
    assert r.status_code == 200
    assert r.json() == {"resumed": False}


def test_refused_resume_clears_a_bad_cookie(client):
    client.cookies.set(authlib.RESUME_COOKIE, "not-a-token", path="/auth")
    r = client.post("/auth/resume", headers=H)
    _refused(r)
    assert authlib.RESUME_COOKIE in r.headers.get("set-cookie", "")


def test_resume_cookie_is_not_an_api_token(client):
    _signup(client)
    raw = client.cookies.get(authlib.RESUME_COOKIE)
    assert raw
    assert client.get("/profile/status", headers={"Authorization": "Bearer " + raw}).status_code == 401


def test_resume_needs_the_custom_header(client):
    _signup(client)
    r = client.post("/auth/resume")
    assert r.status_code == 403
    assert "access_token" not in r.text
    assert "access_token" in client.post("/auth/resume", headers=H).json()  # the cookie itself was left alone


def test_resume_without_a_cookie_fails(client):
    _refused(client.post("/auth/resume", headers=H))


def test_logout_ends_resume(client):
    _, r = _signup(client)
    tok = r.json()["access_token"]
    assert client.post("/auth/logout", headers={"Authorization": "Bearer " + tok}).status_code == 204
    _refused(client.post("/auth/resume", headers=H))


def test_logout_revokes_even_a_stolen_cookie(client):
    _, r = _signup(client)
    raw = client.cookies.get(authlib.RESUME_COOKIE)
    client.post("/auth/logout", headers={"Authorization": "Bearer " + r.json()["access_token"]})
    client.cookies.set(authlib.RESUME_COOKIE, raw, path="/auth")
    _refused(client.post("/auth/resume", headers=H))


def test_resume_stops_after_the_session_age_limit(client):
    from backend.models.models import AuthSession
    _, r = _signup(client)
    sid = authlib.decode_token(r.json()["access_token"])["sid"]
    db = client.session_factory()
    row = db.get(AuthSession, sid)
    row.created_at = row.created_at - timedelta(days=config.RESUME_DAYS + 1)
    db.commit(); db.close()
    _refused(client.post("/auth/resume", headers=H))


def test_survives_a_restart_with_the_same_signing_key(client):
    # A restart keeps SECRET_KEY on Render (set once, by generateValue), so a cookie signed before still verifies.
    _signup(client)
    raw = client.cookies.get(authlib.RESUME_COOKIE)
    assert authlib.decode_resume_token(raw)
    client.cookies.clear()
    client.cookies.set(authlib.RESUME_COOKIE, raw, path="/auth")
    assert client.post("/auth/resume", headers=H).status_code == 200


def test_wrong_password_sets_no_cookie(client):
    email, _ = _signup(client)
    client.cookies.clear()
    r = client.post("/auth/login", json={"email": email, "password": "Wrong-Horse-Battery-9"})
    assert r.status_code == 401
    assert "set-cookie" not in r.headers
