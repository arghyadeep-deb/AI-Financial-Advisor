import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from backend.core import auth as authlib
from backend.core import throttle
from backend.core.config import config
from backend.core.database import get_db
from backend.core.dependencies import AuthContext, get_auth_context
from backend.schemas.schemas import (
    AuthResponse, LoginRequest, MessageOnly, PasswordResetConfirm,
    PasswordResetRequest, SignupRequest,
)
from backend.services.auth_service import AuthService
from backend.schemas.mfa import MfaChallengeResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _ip_admission(bucket: str, limit_name: str):
    """Per-client-IP attempt limit, stored under a hash of the IP (the raw address is never persisted)."""
    def dependency(request: Request, db: Session = Depends(get_db)) -> None:
        # request.client.host only: X-Forwarded-For is client-controlled and ignored. Behind a reverse
        # proxy every user shares the proxy address; a trusted-proxy setting belongs to deployment.
        source = request.client.host if request.client else "unknown"
        key = f"auth-ip:{bucket}:" + hashlib.sha256(source[:256].encode()).hexdigest()
        window = config.AUTH_IP_WINDOW_SECONDS
        if not throttle.consume_attempt(db, key, max_attempts=getattr(config, limit_name),
                                        window_seconds=window, lock_seconds=window):
            retry = throttle.seconds_locked(db, key) or window
            raise HTTPException(429, "Too many requests. Try again later.", headers={"Retry-After": str(retry)})
    return dependency


def _set_resume_cookie(response: Response, result: dict, db: Session) -> None:
    """Attach the stay-signed-in cookie to a finished sign-in (not to an MFA challenge)."""
    if config.RESUME_DAYS <= 0 or not isinstance(result, dict) or "access_token" not in result:
        return
    claims = authlib.decode_token(result["access_token"])
    if not claims or result.get("mfa_enrollment_required"):
        return
    created = AuthService(db).session_created_at(claims["sid"])
    if created is None:
        return
    response.set_cookie(
        authlib.RESUME_COOKIE, authlib.create_resume_token(int(claims["sub"]), claims["sid"], created),
        max_age=config.RESUME_DAYS * 86400, path="/auth", httponly=True,
        secure=config.is_production_like, samesite="strict")


def _clear_resume_cookie(response: Response) -> None:
    response.delete_cookie(authlib.RESUME_COOKIE, path="/auth", httponly=True,
                           secure=config.is_production_like, samesite="strict")


@router.post("/signup", response_model=AuthResponse,
             dependencies=[Depends(_ip_admission("signup", "AUTH_IP_SIGNUP_LIMIT"))])
def signup(payload: SignupRequest, response: Response, db: Session = Depends(get_db)):
    """Register a new user. Returns a short-lived access token."""
    result = AuthService(db).signup(payload.email, payload.full_name, payload.password, payload.adult_confirmed)
    _set_resume_cookie(response, result, db)
    return result


@router.post("/login", response_model=AuthResponse | MfaChallengeResponse,
             dependencies=[Depends(_ip_admission("login", "AUTH_IP_LOGIN_LIMIT"))])
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Login with email and password. Failures are generic and rate limited."""
    result = AuthService(db).login(payload.email, payload.password)
    _set_resume_cookie(response, result, db)
    return result


@router.post("/resume", response_model=AuthResponse)
def resume(request: Request, db: Session = Depends(get_db)):
    """Swap the stay-signed-in cookie for a new access token after a reload or a server restart.

    The custom header keeps other sites from calling this (it forces a CORS preflight), on top of
    the cookie being SameSite=Strict, HttpOnly and scoped to /auth.
    """
    from fastapi.responses import JSONResponse
    if request.headers.get("x-advisor-resume") != "1":
        return Response(status_code=403)
    claims = authlib.decode_resume_token(request.cookies.get(authlib.RESUME_COOKIE, ""))
    result = AuthService(db).resume(claims) if claims else None
    if not result:
        # Not signed in is a normal answer here (every page load asks), so it is not an error status.
        none = JSONResponse({"resumed": False})
        if request.cookies.get(authlib.RESUME_COOKIE):
            _clear_resume_cookie(none)
        return none
    sid, created = result.pop("_sid"), result.pop("_created_at")
    out = JSONResponse(AuthResponse(**result).model_dump())
    out.set_cookie(authlib.RESUME_COOKIE, authlib.create_resume_token(result["user_id"], sid, created),
                   max_age=config.RESUME_DAYS * 86400, path="/auth", httponly=True,
                   secure=config.is_production_like, samesite="strict")
    return out


@router.post("/logout", status_code=204)
def logout(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    """Revoke the current session; the token stops working immediately."""
    AuthService(db).logout(ctx.session_id, ctx.user.id)
    out = Response(status_code=204)
    _clear_resume_cookie(out)
    return out


@router.post("/password-reset/request", response_model=MessageOnly, status_code=202,
             dependencies=[Depends(_ip_admission("reset", "AUTH_IP_RESET_LIMIT"))])
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    """Always answers identically, whether or not the account exists."""
    AuthService(db).request_reset(payload.email)
    return MessageOnly(message="If an account exists for that address, recovery instructions have been issued.")


@router.post("/password-reset/confirm", response_model=MessageOnly)
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    """Single-use token; revokes every existing session for the account."""
    AuthService(db).confirm_reset(payload.token, payload.new_password)
    return MessageOnly(message="Password updated. Please sign in again.")
