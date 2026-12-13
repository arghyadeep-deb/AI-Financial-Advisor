# ── Load .env FIRST before anything else ─────────────────────────────────────
import logging
import os
import sys
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

# ── Add project root to Python path ──────────────────────────────────────────
# This ensures all root-level folders (agents, engines, rag, etc.)
# are importable from anywhere in the project
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Windows consoles default to cp1252; never let a log/print crash a request.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except Exception:
        pass

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.controllers.analysis_controller import router as analysis_router
from backend.controllers.auth_controller import router as auth_router
from backend.controllers.chat_controller import router as chat_router
from backend.controllers.education_controller import router as education_router
from backend.controllers.household_controller import router as household_router
from backend.controllers.mfa_controller import router as mfa_router
from backend.controllers.pilot_controller import router as pilot_router
from backend.controllers.planning_controller import router as planning_router
from backend.controllers.platform_controller import router as platform_router
from backend.controllers.portfolio_controller import router as portfolio_router
from backend.controllers.profile_controller import router as profile_router
from backend.controllers.research_controller import router as research_router
from backend.controllers.statement_controller import router as statement_router
from backend.controllers.support_controller import router as support_router
from backend.controllers.tax_controller import router as tax_router
from backend.controllers.tax_suggestions_controller import router as tax_suggestions_router
from backend.controllers.analysis_controller import export_router as analysis_export_router
from backend.controllers.thread_controller import router as thread_router
from backend.controllers.transaction_controller import router as transaction_router
from backend.core import errors
from backend.core.config import config

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("advisor")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if "APP_ENV" not in os.environ:
        log.warning("APP_ENV is not set: running as %r (production checks are %s). Set APP_ENV=production "
                    "for any deployed instance.", config.APP_ENV,
                    "ON" if config.is_production_like else "OFF")
    # Refuse unsafe production configuration before serving anything.
    config.validate()
    if config._ephemeral_key:
        log.warning("SECRET_KEY not set: using an ephemeral per-process key (tokens expire on restart). "
                    "Never do this outside local development.")
    from backend.core.database import init_db
    state = init_db()
    log.info("database ready (schema %s)", (state or {}).get("current") or (state or {}).get("after", {}).get("current"))
    task = None
    if config.OPERATIONS_IN_PROCESS:
        import asyncio
        from backend.core import background
        task = asyncio.create_task(background.run_forever())
        log.info("operations run inside the web process every %s seconds", config.OPERATIONS_TICK_SECONDS)
    try:
        yield
    finally:
        if task:
            task.cancel()


def docs_urls(production_like: bool) -> dict:
    """Interactive API docs and the schema are for development only."""
    if production_like:
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}
    return {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}


app = FastAPI(
    title="AI Financial Advisor API",
    description="Intelligent financial advisory platform for Indian investors",
    version="1.1.0",
    lifespan=lifespan,
    **docs_urls(config.is_production_like),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,           # explicit origins; never "*" with credentials
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Retry-After"],
)
errors.install(app)


@app.get("/health", tags=["System"])
def health():
    """Liveness only: no database, provider or secret details."""
    return {"status": "ok", "service": "AI Financial Advisor API", "version": app.version}


@app.get("/health/db", tags=["System"])
def health_db():
    """Keep-awake check: one trivial query. No user data, no details on failure."""
    from sqlalchemy import text
    from fastapi.responses import JSONResponse
    from backend.core.database import SessionLocal
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        log.warning("database health check failed")
        return JSONResponse({"status": "unavailable"}, status_code=503, headers={"Cache-Control": "no-store"})
    return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})


@app.get("/")
def root():
    return {"message": "AI Financial Advisor API is running"}


for _router in (
    auth_router, mfa_router, profile_router, analysis_router, chat_router, thread_router,
    platform_router, statement_router, planning_router, education_router, research_router,
    portfolio_router, tax_router, household_router, transaction_router, pilot_router, support_router,
    tax_suggestions_router, analysis_export_router,
):
    app.include_router(_router)


# ── Web UI: the React build in frontend/dist (npm run build in frontend/app), served at /app ────
_DIST_DIR = os.path.join(ROOT_DIR, "frontend", "dist")
_UI_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
           "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def ui_security_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/app" or request.url.path.startswith("/app/"):
        response.headers["Content-Security-Policy"] = _UI_CSP     # scoped: Swagger/ReDoc keep working
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-cache"
    return response


if os.path.isfile(os.path.join(_DIST_DIR, "index.html")):
    app.mount("/app", StaticFiles(directory=_DIST_DIR, html=True), name="web-ui")
else:
    log.error("Web UI not served: %s is missing. Build it with `npm ci && npm run build` in frontend/app "
              "(the API itself still works).", os.path.join(_DIST_DIR, "index.html"))
