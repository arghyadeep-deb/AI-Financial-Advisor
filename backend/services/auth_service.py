"""Authentication lifecycle (T108 / T113, F001-FR06, FR09).

Single auth service: signup, login (with legacy-hash migration), logout,
password recovery.  Responses to login/recovery failures are generic and do
not reveal whether an account exists.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core import auth as authlib
from backend.core import throttle
from backend.core.config import config
from backend.models.models import AuthSession, PasswordResetToken, User, utcnow
from backend.services.household_service import ADULT_SIGNUP_ASSURANCE, ADULT_SIGNUP_STATEMENT_VERSION

log = logging.getLogger("advisor.auth")

GENERIC_LOGIN_ERROR = "Incorrect email or password."
_COMMON_PASSWORDS = {
    "password", "password1", "password123", "1234567890", "12345678910", "qwertyuiop",
    "iloveyou12", "admin12345", "letmein123", "welcome123", "changeme123",
}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def validate_new_password(password: str, email: str = "") -> None:
    if not isinstance(password, str) or len(password) < config.MIN_PASSWORD_LENGTH:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
    if len(password) > 128:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Password must be at most 128 characters.")
    low = password.lower()
    if low in _COMMON_PASSWORDS or (email and low == email.lower()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a less common password.")


# Delivery hook for recovery tokens.  No mail provider is approved yet
# (release-gates D06/D09), so in production-like environments the default
# delivers nowhere and the token is never exposed.
def _default_delivery(email: str, token: str) -> None:
    if not config.is_production_like:
        log.info("password-reset token issued (dev/test only) for a registered account")


recovery_delivery: Callable[[str, str], None] = _default_delivery


class AuthService:

    def __init__(self, db: Session):
        self.db = db

    # ── helpers ───────────────────────────────────────────────────────────
    def _issue(self, user: User, *, mfa_verified=False) -> dict:
        now = _now()
        sid = authlib.new_session_id()
        self.db.add(AuthSession(
            id=sid, user_id=user.id, created_at=now,
            expires_at=now + timedelta(minutes=config.ACCESS_TOKEN_MINUTES),
            mfa_verified=mfa_verified,
        ))
        self.db.commit()
        return {
            "access_token": authlib.create_access_token(user.id, sid),
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "expires_in": config.ACCESS_TOKEN_MINUTES * 60,
            "mfa_enrollment_required": bool(config.MFA_REQUIRED and not mfa_verified),
        }

    def resume(self, claims: dict) -> Optional[dict]:
        """A fresh access token for a live session named by a resume cookie, or None."""
        now = _now()
        row = self.db.get(AuthSession, claims.get("sid"))
        if row is None or row.revoked_at is not None or str(row.user_id) != claims.get("sub"):
            return None
        if row.created_at + timedelta(days=config.RESUME_DAYS) <= now:
            return None
        user = self.db.get(User, row.user_id)
        if not user or not user.is_active:
            return None
        from backend.models.models import MfaCredential
        credential = self.db.get(MfaCredential, user.id)
        if (config.MFA_REQUIRED or (credential and credential.enabled)) and not row.mfa_verified:
            return None
        row.expires_at = now + timedelta(minutes=config.ACCESS_TOKEN_MINUTES)
        self.db.commit()
        return {
            "access_token": authlib.create_access_token(user.id, row.id),
            "user_id": user.id, "full_name": user.full_name, "email": user.email,
            "expires_in": config.ACCESS_TOKEN_MINUTES * 60, "mfa_enrollment_required": False,
            "_sid": row.id, "_created_at": row.created_at,
        }

    def session_created_at(self, session_id: str) -> Optional[datetime]:
        row = self.db.get(AuthSession, session_id)
        return row.created_at if row else None

    def revoke_user_sessions(self, user_id: int, reason: str) -> int:
        res = self.db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=_now(), revoked_reason=reason)
        )
        return res.rowcount or 0

    # ── signup ────────────────────────────────────────────────────────────
    def signup(self, email: str, full_name: str, password: str, adult_confirmed: bool) -> dict:
        if adult_confirmed is not True:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                "You must confirm that you are 18 or older to create an account.")
        email = email.strip().lower()
        close = config.pilot_signup_close_date
        if close and datetime.now(timezone(timedelta(hours=5, minutes=30))).date() > close:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                f"The pilot has ended: new sign-ups closed after {close.day} {close.strftime('%B %Y')}. "
                                "Existing accounts can still sign in.")
        if config.SIGNUP_INVITE_ONLY and email not in config.SIGNUP_ALLOWED_EMAILS:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "This pilot is invite-only. Ask the person running it to add your email.")
        validate_new_password(password, email)
        existing = self.db.query(User).filter(func.lower(User.email) == email).first()
        if existing:
            # Known limitation: signup cannot be enumeration-proof without
            # e-mail verification (feature 008/013).  Recorded in the handoff.
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered. Please login instead.")
        user = User(email=email, full_name=full_name.strip(),
                    hashed_password=authlib.hash_password(password),
                    password_scheme=authlib.SCHEME_ARGON2, password_changed_at=_now(),
                    adult_declared_at=utcnow(), adult_statement_version=ADULT_SIGNUP_STATEMENT_VERSION,
                    adult_assurance=ADULT_SIGNUP_ASSURANCE)
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered. Please login instead.")
        self.db.refresh(user)
        log.info("user created id=%s", user.id)
        return self._issue(user)

    # ── login ─────────────────────────────────────────────────────────────
    def login(self, email: str, password: str) -> dict:
        email = email.strip().lower()
        locked = throttle.seconds_locked(self.db, email)
        if locked:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many failed sign-in attempts. Try again later.",
                headers={"Retry-After": str(locked)},
            )

        user = self.db.query(User).filter(func.lower(User.email) == email).first()
        ok = False
        if user is None:
            authlib.burn_password_check(password)
        elif user.password_scheme == authlib.SCHEME_LEGACY:
            ok = authlib.verify_legacy(password, user.hashed_password)
            if not ok:
                authlib.burn_password_check(password)
        else:
            ok = authlib.verify_argon2(password, user.hashed_password)

        # Inactive accounts fail identically to wrong credentials.
        if not ok or not user.is_active:
            throttle.record_failure(self.db, email)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, GENERIC_LOGIN_ERROR)

        throttle.record_success(self.db, email)
        if user.password_scheme == authlib.SCHEME_LEGACY or authlib.needs_rehash(user.hashed_password):
            user.hashed_password = authlib.hash_password(password)
            user.password_scheme = authlib.SCHEME_ARGON2
            user.password_changed_at = _now()
            self.db.commit()
            log.info("password rehashed to argon2id for user id=%s", user.id)
        from backend.models.models import MfaCredential
        credential = self.db.get(MfaCredential, user.id)
        if credential and credential.enabled:
            from backend.services import mfa_service
            return mfa_service.challenge(self.db, user, credential)
        return self._issue(user)

    # ── logout ────────────────────────────────────────────────────────────
    def logout(self, session_id: str, user_id: int) -> None:
        self.db.execute(
            update(AuthSession)
            .where(AuthSession.id == session_id, AuthSession.user_id == user_id,
                   AuthSession.revoked_at.is_(None))
            .values(revoked_at=_now(), revoked_reason="logout")
        )
        self.db.commit()

    # ── recovery ──────────────────────────────────────────────────────────
    def request_reset(self, email: str) -> None:
        """Always returns without revealing whether the account exists."""
        email = email.strip().lower()
        bucket = 'recovery:' + email
        if not throttle.consume_attempt(self.db, bucket):
            return  # same 202 body, including throttled unknown accounts
        user = self.db.query(User).filter(func.lower(User.email) == email).first()
        if not user or not user.is_active:
            return
        if (recovery_delivery is _default_delivery and config.is_production_like
                and not config.reset_email_enabled):
            return  # no way to deliver a link: issue no token at all
        token = authlib.new_recovery_token()
        now = _now()
        self.db.add(PasswordResetToken(
            user_id=user.id, token_hash=authlib.digest_token(token), created_at=now,
            expires_at=now + timedelta(minutes=config.PASSWORD_RESET_MINUTES)))
        try:
            if recovery_delivery is _default_delivery:
                from backend.services.mail_service import enqueue
                enqueue(self.db, user.id, 'reset:' + authlib.digest_token(token)[:40],
                    'password_reset', {'token': token}, now + timedelta(minutes=config.PASSWORD_RESET_MINUTES))
                self.db.commit()
            else:
                # Compatibility injection seam for the existing offline tests.
                self.db.commit()
                recovery_delivery(user.email, token)
        except Exception:      # delivery failure must not change the response
            self.db.rollback()
            log.warning("recovery delivery unavailable")

    def confirm_reset(self, token: str, new_password: str) -> None:
        digest = authlib.digest_token(token or "")
        row = self.db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == digest).first()
        now = _now()
        invalid = HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired recovery token.")
        if not row or row.used_at is not None or row.expires_at <= now:
            raise invalid
        user = self.db.get(User, row.user_id)
        if not user or not user.is_active:
            raise invalid
        validate_new_password(new_password, user.email)
        # Atomic single-use claim: only one concurrent request can flip used_at.
        claimed = self.db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.id == row.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        ).rowcount
        if claimed != 1:
            self.db.rollback()
            raise invalid
        user.hashed_password = authlib.hash_password(new_password)
        user.password_scheme = authlib.SCHEME_ARGON2
        user.password_changed_at = now
        self.db.execute(   # invalidate any other outstanding recovery tokens
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now))
        from backend.models.models import MfaChallenge
        self.db.query(MfaChallenge).filter_by(user_id=user.id).delete(synchronize_session=False)
        # Invalidate challenges BEFORE session revocation. A verifier already
        # holding a challenge must finish first, so its new session is revoked.
        self.revoke_user_sessions(user.id, "password_reset")
        throttle.record_success(self.db, user.email)
        self.db.commit()

    def list_sessions(self, user_id: int) -> list[AuthSession]:
        return self.db.query(AuthSession).filter(AuthSession.user_id == user_id).order_by(AuthSession.created_at.desc()).all()

    def revoke_session(self, user_id: int, session_id: str) -> None:
        row = self.db.query(AuthSession).filter_by(id=session_id, user_id=user_id).first()
        if row is None:
            raise HTTPException(404, "Session not found.")
        if row.revoked_at is None:
            row.revoked_at, row.revoked_reason = _now(), "user_revoked"
        self.db.commit()

    def reauthenticate(self, user: User, password: str) -> None:
        key = "reauth:" + str(user.id)
        locked = throttle.seconds_locked(self.db, key)
        if locked:
            raise HTTPException(429, "Try again later.", headers={"Retry-After": str(locked)})
        verify = authlib.verify_legacy if user.password_scheme == authlib.SCHEME_LEGACY else authlib.verify_argon2
        if not verify(password, user.hashed_password):
            throttle.record_failure(self.db, key)
            raise HTTPException(401, GENERIC_LOGIN_ERROR)
        throttle.record_success(self.db, key)

    def change_password(self, user: User, password: str, new_password: str) -> None:
        self.reauthenticate(user, password)
        validate_new_password(new_password, user.email)
        user.hashed_password = authlib.hash_password(new_password)
        user.password_scheme = authlib.SCHEME_ARGON2
        user.password_changed_at = _now()
        self.db.execute(update(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)).values(used_at=_now()))
        from backend.models.models import MfaChallenge
        self.db.query(MfaChallenge).filter_by(user_id=user.id).delete(synchronize_session=False)
        self.revoke_user_sessions(user.id, "password_change")
        self.db.commit()
