"""Application configuration (T108 / F001-FR12).

Secrets have no usable fallback in production: ``Config.validate()`` is called
at startup and raises ``ConfigError`` for a missing, placeholder or short
signing key.  Development and test modes may use an explicitly generated
ephemeral key, never a constant shared across installs.
"""
import os
import re
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Project root = AI ADVISORY/
BASE_DIR = Path(__file__).parent.parent.parent

def _storage_keys_json(given, seed):
    """Keys as given; or, when none are given and a seed is, one Fernet key k1 derived from the seed."""
    if given.strip() not in ("", "{}") or not seed.strip():
        return given
    import base64
    import hashlib
    import json
    key = base64.urlsafe_b64encode(hashlib.sha256(seed.strip().encode()).digest()).decode()
    return json.dumps({"k1": key})


_PLACEHOLDER_SECRETS = {
    "", "changeme", "changeme-in-production", "secret", "password",
    "your-secret-key", "your_secret_key", "replace-me", "replace_me", "test",
}
MIN_SECRET_LENGTH = 32


class ConfigError(RuntimeError):
    """Raised when configuration is unsafe for the selected APP_ENV."""


def _key_list(base: str, count: int = 3) -> list:
    """NAME, NAME_1 .. NAME_<count> from the environment: non-empty, de-duplicated, in order."""
    names = [base] + [f"{base}_{i}" for i in range(1, count + 1)]
    return list(dict.fromkeys(v.strip() for v in (os.getenv(n) or "" for n in names) if v.strip()))


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    BILLING_MODE = os.getenv("BILLING_MODE", "free_pilot").strip().lower()   # paid billing is deferred
    TAX_SANDBOX_ENABLED = os.getenv("TAX_SANDBOX_ENABLED", "false").strip().lower() == "true"
    SYNTHETIC_MANUAL_CASH_ENABLED = os.getenv('SYNTHETIC_MANUAL_CASH_ENABLED', 'false').lower() == 'true'
    SYNTHETIC_HOUSEHOLDS_ENABLED = os.getenv('SYNTHETIC_HOUSEHOLDS_ENABLED', 'false').lower() == 'true'
    # Owner testing switch for the invite-only pilot: turns on Household, Protection and named stock ideas
    # in production. It only takes effect while sign-up is invite-only with a non-empty invite list, so
    # opening sign-up to the public switches these features off again. See docs/pilot/before-public-launch.md.
    PILOT_PREVIEW_FEATURES = os.getenv('PILOT_PREVIEW_FEATURES', 'false').strip().lower() == 'true'
    # Goal tracking, text-PDF statement import and AMFI fund values are NOT part of the invite-only preview:
    # they follow PILOT_PREVIEW_FEATURES but stay on with open sign-up. Each can be set on its own
    # (GOAL_TRACKING_ENABLED / STATEMENT_PDF_ENABLED = true|false); unset means "same as PILOT_PREVIEW_FEATURES".
    GOAL_TRACKING_ENABLED = (os.getenv('GOAL_TRACKING_ENABLED', '').strip().lower() == 'true') if os.getenv('GOAL_TRACKING_ENABLED', '').strip() else None
    STATEMENT_PDF_ENABLED = (os.getenv('STATEMENT_PDF_ENABLED', '').strip().lower() == 'true') if os.getenv('STATEMENT_PDF_ENABLED', '').strip() else None
    # Mutual fund NAVs from AMFI's free public file (NAVAll.txt), downloaded server-side and cached in
    # memory. Only ever used while the pilot preview is active (see amfi_nav_active); on by default
    # there, and AMFI_NAV_ENABLED=false turns the download off while keeping the rest of the preview.
    AMFI_NAV_ENABLED = os.getenv('AMFI_NAV_ENABLED', 'true').strip().lower() == 'true'
    AMFI_NAV_REFRESH_HOURS = min(24, max(1, _int('AMFI_NAV_REFRESH_HOURS', 12)))  # at most a few downloads a day
    AMFI_NAV_URL = os.getenv('AMFI_NAV_URL', 'https://www.amfiindia.com/spages/NAVAll.txt').strip()  # AMFI hosts only

    MAIL_PROVIDER = os.getenv('MAIL_PROVIDER', 'fake')
    MAIL_LIVE_ENABLED = os.getenv('MAIL_LIVE_ENABLED', 'false').lower() == 'true'
    RESEND_API_KEY = os.getenv('RESEND_API_KEY', '')
    MAIL_FROM = os.getenv('MAIL_FROM', '')
    MAIL_DAILY_LIMIT = _int('MAIL_DAILY_LIMIT', 100)
    NOTIFICATION_EMAIL_ENABLED = os.getenv('NOTIFICATION_EMAIL_ENABLED', 'false').lower() == 'true'
    # Shown on the Forgot password screen while reset emails are off: the contact and support
    # address from the privacy notice (docs/legal-drafts/privacy-notice-DRAFT.md, section 1).
    SUPPORT_EMAIL = os.getenv('SUPPORT_EMAIL', 'arghyadeepdeb020703@gmail.com').strip()
    MFA_REQUIRED = os.getenv('MFA_REQUIRED', 'false').lower() == 'true'
    RECEIPT_SOURCE_LIMIT = _int('RECEIPT_SOURCE_LIMIT', 10)
    RECEIPT_GLOBAL_LIMIT = _int('RECEIPT_GLOBAL_LIMIT', 1000)
    RECEIPT_WINDOW_SECONDS = _int('RECEIPT_WINDOW_SECONDS', 900)

    # Offline controls. No implicit key, journal location, or real-data opt-in.
    ANALYSIS_DAILY_LIMIT = _int("ANALYSIS_DAILY_LIMIT", 100)
    CHAT_DAILY_LIMIT = _int("CHAT_DAILY_LIMIT", 200)
    UPLOAD_DAILY_LIMIT = _int("UPLOAD_DAILY_LIMIT", 20)
    STORAGE_DAILY_BYTES = _int("STORAGE_DAILY_BYTES", 50 * 1024 * 1024)
    SUPPRESSION_JOURNAL = os.getenv("SUPPRESSION_JOURNAL", "")
    PRIVATE_STORAGE_ROOT = os.getenv("PRIVATE_STORAGE_ROOT", "")
    # A host that cannot hold a hand-made key (Render's generateValue) may give STORAGE_KEY_SEED instead:
    # the Fernet key k1 is derived from it. Changing or losing the seed makes stored files unreadable.
    STORAGE_KEYS_JSON = _storage_keys_json(os.getenv("STORAGE_KEYS_JSON", "{}"), os.getenv("STORAGE_KEY_SEED", ""))
    STORAGE_ACTIVE_KEY = os.getenv("STORAGE_ACTIVE_KEY", "")
    SOURCE_RETENTION_DAYS = _int("SOURCE_RETENTION_DAYS", 30)
    EXPORT_TTL_SECONDS = _int("EXPORT_TTL_SECONDS", 300)
    EXPORT_DAILY_LIMIT = _int("EXPORT_DAILY_LIMIT", 10)
    BACKUP_RETENTION_DAYS = _int("BACKUP_RETENTION_DAYS", 30)
    SYNTHETIC_STATEMENTS_ENABLED = os.getenv("SYNTHETIC_STATEMENTS_ENABLED", "false").lower() == "true"
    # Pilot switch for importing users' own CSV/text statements. Allowed in production, but only with
    # encrypted private storage, the size limits below and a source retention of 30 days or less.
    STATEMENT_IMPORT_ENABLED = os.getenv("STATEMENT_IMPORT_ENABLED", "false").strip().lower() == "true"
    STATEMENT_MAX_BYTES = _int("STATEMENT_MAX_BYTES", 1024 * 1024)
    STATEMENT_MAX_ROWS = _int("STATEMENT_MAX_ROWS", 10000)
    STATEMENT_TIMEOUT_SECONDS = _int("STATEMENT_TIMEOUT_SECONDS", 5)
    # Text-PDF statements (pilot preview only): same byte and row limits as CSV, plus a page cap.
    STATEMENT_MAX_PAGES = _int("STATEMENT_MAX_PAGES", 50)
    RETENTION_INTERVAL_SECONDS = _int("RETENTION_INTERVAL_SECONDS", 3600)
    WORKER_STALE_SECONDS = _int("WORKER_STALE_SECONDS", 300)
    SOURCE_STORAGE_LIMIT_BYTES = _int("SOURCE_STORAGE_LIMIT_BYTES", 100 * 1024 * 1024)
    MODEL_DAILY_COST_PAISE = _int("MODEL_DAILY_COST_PAISE", 0)
    MODEL_DAILY_TOKEN_LIMIT = _int("MODEL_DAILY_TOKEN_LIMIT", 0)
    GLOBAL_MODEL_DAILY_COST_PAISE = _int("GLOBAL_MODEL_DAILY_COST_PAISE", 0)

    # ── Environment ───────────────────────────────────────────────────────
    # production | staging | development | test.  Unknown values are treated
    # as production so a typo can never weaken the checks.
    APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

    # ── Database ──────────────────────────────────────────────────────────
    # Hosts hand out postgres:// or postgresql:// addresses; only the psycopg 3 driver is installed.
    DATABASE_URL = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'advisor.db').as_posix()}"
    ))

    # External Postgres (for example Supabase). All optional; see docs/operations/free-hosting-setup.md.
    # DATABASE_SSLMODE: "require" for hosted databases. Empty keeps the driver default (local Docker Postgres).
    # DATABASE_DISABLE_PREPARED_STATEMENTS: "true" for a transaction pooler (Supabase port 6543), which has no prepared statements.
    DATABASE_SSLMODE = os.getenv("DATABASE_SSLMODE", "").strip().lower()
    DATABASE_DISABLE_PREPARED_STATEMENTS = os.getenv("DATABASE_DISABLE_PREPARED_STATEMENTS", "").strip().lower() == "true"
    DATABASE_POOL_SIZE = _int("DATABASE_POOL_SIZE", 5)

    # Run retention, export expiry, deletions and notices inside the web process (no separate worker).
    # Docker compose keeps its own "operations" service and leaves this off.
    OPERATIONS_IN_PROCESS = os.getenv("OPERATIONS_IN_PROCESS", "false").strip().lower() == "true"
    OPERATIONS_TICK_SECONDS = _int("OPERATIONS_TICK_SECONDS", 60)

    # ── Auth ──────────────────────────────────────────────────────────────
    # SECRET_KEY signs access tokens only.  It is never used to hash passwords.
    SECRET_KEY        = os.getenv("SECRET_KEY", "")
    # Previous signing keys still accepted for verification during rotation
    # (comma separated).  Tokens are always issued with SECRET_KEY.
    SECRET_KEY_PREVIOUS = [k for k in os.getenv("SECRET_KEY_PREVIOUS", "").split(",") if k.strip()]
    # The historical HMAC secret.  Needed only to verify legacy password
    # hashes once; a successful login rehashes with Argon2id.
    LEGACY_PASSWORD_SECRET = os.getenv("LEGACY_PASSWORD_SECRET", os.getenv("SECRET_KEY", ""))
    ALGORITHM         = "HS256"
    TOKEN_ISSUER      = os.getenv("TOKEN_ISSUER", "ai-advisory")
    TOKEN_AUDIENCE    = os.getenv("TOKEN_AUDIENCE", "ai-advisory-api")
    ACCESS_TOKEN_MINUTES = _int("ACCESS_TOKEN_MINUTES", 60)
    # "Stay signed in": an HttpOnly cookie lets the page get a fresh access token after a reload or a
    # server restart, for at most this many days from sign-in. 0 turns it off.
    RESUME_DAYS = _int("RESUME_DAYS", 7)
    PASSWORD_RESET_MINUTES = _int("PASSWORD_RESET_MINUTES", 30)
    MIN_PASSWORD_LENGTH = _int("MIN_PASSWORD_LENGTH", 10)

    # Login protection
    LOGIN_MAX_FAILURES   = _int("LOGIN_MAX_FAILURES", 5)
    LOGIN_WINDOW_SECONDS = _int("LOGIN_WINDOW_SECONDS", 900)
    LOGIN_LOCK_SECONDS   = _int("LOGIN_LOCK_SECONDS", 900)
    # Per-client-IP admission limits for the unauthenticated auth endpoints. Deliberately generous
    # relative to LOGIN_MAX_FAILURES (they only stop one address spraying many accounts).
    AUTH_IP_WINDOW_SECONDS = _int("AUTH_IP_WINDOW_SECONDS", 900)
    AUTH_IP_LOGIN_LIMIT    = _int("AUTH_IP_LOGIN_LIMIT", 100)
    AUTH_IP_SIGNUP_LIMIT   = _int("AUTH_IP_SIGNUP_LIMIT", 30)
    # Invite-only pilot: when on, only the listed addresses may create an account.
    SIGNUP_INVITE_ONLY     = os.getenv("SIGNUP_INVITE_ONLY", "false").strip().lower() == "true"
    SIGNUP_ALLOWED_EMAILS  = frozenset(
        e.strip().lower() for e in os.getenv("SIGNUP_ALLOWED_EMAILS", "").split(",") if e.strip())
    AUTH_IP_RESET_LIMIT    = _int("AUTH_IP_RESET_LIMIT", 30)
    # Pilot end: new sign-ups are refused after this date (inclusive of the whole day, India time).
    # ISO date, YYYY-MM-DD. Empty means no end date. Existing accounts can still sign in.
    PILOT_SIGNUP_CLOSES_AFTER = os.getenv("PILOT_SIGNUP_CLOSES_AFTER", "").strip()

    # ── LLM Keys ──────────────────────────────────────────────────────────
    GROQ_KEYS = [
        os.getenv("GROQ_API_KEY"),
        os.getenv("GROQ_API_KEY_1"),
        os.getenv("GROQ_API_KEY_2"),
        os.getenv("GROQ_API_KEY_3"),
        os.getenv("GROQ_API_KEY_4"),
    ]
    GROQ_KEYS = [k for k in GROQ_KEYS if k]

    GOOGLE_KEYS = [
        os.getenv("GOOGLE_API_KEY_1"),
        os.getenv("GOOGLE_API_KEY_2"),
        os.getenv("GOOGLE_API_KEY_3"),
        os.getenv("GOOGLE_API_KEY_4"),
    ]
    GOOGLE_KEYS = [k for k in GOOGLE_KEYS if k]

    OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")

    # Optional OpenAI-compatible free-tier providers, used after Groq and Gemini
    # (see utils/llm_brain.EXTRA_PROVIDERS). Each: NAME, NAME_1 .. NAME_3.
    OPENROUTER_KEYS = _key_list("OPENROUTER_API_KEY")
    CEREBRAS_KEYS   = _key_list("CEREBRAS_API_KEY")
    MISTRAL_KEYS    = _key_list("MISTRAL_API_KEY")
    SAMBANOVA_KEYS  = _key_list("SAMBANOVA_API_KEY")
    NVIDIA_KEYS     = _key_list("NVIDIA_API_KEY")
    CLOUDFLARE_KEYS = _key_list("CLOUDFLARE_API_TOKEN") if os.getenv("CLOUDFLARE_ACCOUNT_ID") else []
    COHERE_KEYS     = _key_list("COHERE_API_KEY")
    HF_KEYS         = _key_list("HF_TOKEN")
    ZAI_KEYS        = _key_list("ZAI_API_KEY")
    MODELSCOPE_KEYS = _key_list("MODELSCOPE_API_KEY")

    # Hard bound on one model call (seconds) so a cold/unavailable provider
    # cannot hang a request indefinitely.
    LLM_TIMEOUT_SECONDS = _int("LLM_TIMEOUT_SECONDS", 30)
    LLM_MAX_ATTEMPTS    = _int("LLM_MAX_ATTEMPTS", 2)

    # ── Observability ─────────────────────────────────────────────────────
    # Raw prompt/response tracing is OFF unless explicitly enabled.  Even when
    # enabled, only the metadata allow-list in backend/core/telemetry.py is sent.
    TRACING_ENABLED = os.getenv("TELEMETRY_EXPORT_ENABLED", "false").strip().lower() == "true"

    # ── Paths (all shared folders are at project root) ────────────────────
    KB_DIR            = BASE_DIR / "knowledge_base"
    DATA_SOURCES_DIR  = BASE_DIR / "data_sources"
    CACHE_DIR         = BASE_DIR / ".cache"

    # ── API ───────────────────────────────────────────────────────────────
    API_HOST = os.getenv("API_HOST", "127.0.0.1")
    API_PORT = _int("API_PORT", 8000)
    # Render sets RENDER_EXTERNAL_URL to the service's own https address.
    FRONTEND_URL = os.getenv("FRONTEND_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:8000"
    # The public address people open the app at, used to build links in email (password reset).
    # Empty falls back to FRONTEND_URL above. Links are never built from the request's Host header.
    PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "").strip()
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", FRONTEND_URL).split(",") if o.strip()]

    # ── helpers ───────────────────────────────────────────────────────────
    @property
    def statement_import_active(self) -> bool:
        """True when statement uploads are accepted: the pilot switch, or the synthetic sandbox outside production."""
        return self.STATEMENT_IMPORT_ENABLED or (self.SYNTHETIC_STATEMENTS_ENABLED and not self.is_production_like)

    @property
    def pilot_signup_close_date(self):
        from datetime import date
        return date.fromisoformat(self.PILOT_SIGNUP_CLOSES_AFTER) if self.PILOT_SIGNUP_CLOSES_AFTER else None

    @property
    def pilot_preview_active(self) -> bool:
        """True only while the owner's testing switch is on and sign-up is limited to an invite list."""
        return bool(self.PILOT_PREVIEW_FEATURES and self.SIGNUP_INVITE_ONLY and self.SIGNUP_ALLOWED_EMAILS)

    @property
    def amfi_nav_active(self) -> bool:
        """Live AMFI NAV download: AMFI_NAV_ENABLED (default on) while PILOT_PREVIEW_FEATURES is on.
        Works with open sign-up too; it is not tied to the invite list."""
        return bool(self.AMFI_NAV_ENABLED and self.PILOT_PREVIEW_FEATURES)

    @property
    def current_values_active(self) -> bool:
        """Current values and fund NAV matching: on while PILOT_PREVIEW_FEATURES is on, with open sign-up too.
        Adding and removing holdings stays an owner-only preview (pilot_preview_active)."""
        return bool(self.PILOT_PREVIEW_FEATURES)

    @property
    def goal_tracking_active(self) -> bool:
        """Goal tracking: GOAL_TRACKING_ENABLED if set, else PILOT_PREVIEW_FEATURES. Independent of sign-up mode."""
        return bool(self.PILOT_PREVIEW_FEATURES if self.GOAL_TRACKING_ENABLED is None else self.GOAL_TRACKING_ENABLED)

    @property
    def pdf_statements_active(self) -> bool:
        """Text-PDF statement import: STATEMENT_PDF_ENABLED if set, else PILOT_PREVIEW_FEATURES. Independent of sign-up mode."""
        return bool(self.PILOT_PREVIEW_FEATURES if self.STATEMENT_PDF_ENABLED is None else self.STATEMENT_PDF_ENABLED)

    @property
    def households_active(self) -> bool:
        """Household and Protection: the synthetic sandbox outside production, or the invite-only pilot preview."""
        return bool((self.SYNTHETIC_HOUSEHOLDS_ENABLED and not self.is_production_like) or self.pilot_preview_active)

    @property
    def reset_email_enabled(self) -> bool:
        """True only when live mail is fully set up: Resend, the live switch, a key and a sender."""
        return bool(self.MAIL_LIVE_ENABLED and self.MAIL_PROVIDER == 'resend'
                    and self.RESEND_API_KEY and self.MAIL_FROM)

    def reset_link_base(self) -> str:
        """The app's own address for links in mail: PUBLIC_APP_URL, else FRONTEND_URL (else RENDER_EXTERNAL_URL).

        Always from configuration, never from a request. Raises ValueError if unusable.
        """
        base = (self.PUBLIC_APP_URL or self.FRONTEND_URL or '').strip().rstrip('/')
        if not re.fullmatch(r"https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?(?:/[A-Za-z0-9._~-]+)*", base):
            raise ValueError('Invalid app address for mail links')
        if self.is_production_like and not base.startswith('https://'):
            raise ValueError('Mail links need an https app address')
        return base

    @property
    def is_production_like(self) -> bool:
        return self.APP_ENV not in {"development", "dev", "test", "local"}

    def validate(self) -> None:
        """Refuse to start with an unsafe configuration.

        Production-like environments require a strong signing key.  In
        development/test a missing key is replaced by a per-process random key
        (tokens do not survive restart) and a warning is logged by the caller.
        """
        key = self.SECRET_KEY
        if self.MAIL_PROVIDER not in {'fake', 'resend'} or not 0 <= self.MAIL_DAILY_LIMIT <= 100:
            raise ConfigError('Invalid mail provider or daily cap')
        if not (1 <= self.RECEIPT_SOURCE_LIMIT <= self.RECEIPT_GLOBAL_LIMIT <= 10**6 and 1 <= self.RECEIPT_WINDOW_SECONDS <= 86400):
            raise ConfigError('Invalid deletion receipt throttle bounds')
        if self.MAIL_LIVE_ENABLED and (self.MAIL_PROVIDER != 'resend' or not self.RESEND_API_KEY or not self.MAIL_FROM):
            raise ConfigError('Live mail requires Resend credentials and sender')
        if self.MAIL_LIVE_ENABLED:
            try:
                self.reset_link_base()
            except ValueError:
                raise ConfigError('Live mail needs PUBLIC_APP_URL (or FRONTEND_URL) set to the app https address')
        for value in (self.ANALYSIS_DAILY_LIMIT, self.CHAT_DAILY_LIMIT, self.UPLOAD_DAILY_LIMIT,
                      self.STORAGE_DAILY_BYTES, self.EXPORT_DAILY_LIMIT, self.SOURCE_STORAGE_LIMIT_BYTES,
                      self.MODEL_DAILY_COST_PAISE, self.MODEL_DAILY_TOKEN_LIMIT, self.GLOBAL_MODEL_DAILY_COST_PAISE):
            if type(value) is not int or not 0 <= value <= 10**13:
                raise ConfigError("Invalid resource limit")
        if not (60 <= self.RETENTION_INTERVAL_SECONDS <= 86400 and 30 <= self.WORKER_STALE_SECONDS <= 3600):
            raise ConfigError("Invalid operations scheduling bounds")
        if not (1 <= self.SOURCE_RETENTION_DAYS <= 3650 and 1 <= self.BACKUP_RETENTION_DAYS <= 3650
                and 1 <= self.EXPORT_TTL_SECONDS <= 3600 and 1 <= self.STATEMENT_MAX_BYTES <= 10*1024*1024
                and 1 <= self.STATEMENT_MAX_ROWS <= 10000 and 1 <= self.STATEMENT_TIMEOUT_SECONDS <= 30
                and 1 <= self.STATEMENT_MAX_PAGES <= 200):
            raise ConfigError("Invalid retention or parser bounds")
        if not (1 <= self.AUTH_IP_WINDOW_SECONDS <= 86400 and
                all(1 <= v <= 10**6 for v in (self.AUTH_IP_LOGIN_LIMIT, self.AUTH_IP_SIGNUP_LIMIT, self.AUTH_IP_RESET_LIMIT))):
            raise ConfigError("Invalid per-IP auth throttle bounds")
        if self.BILLING_MODE != "free_pilot":
            raise ConfigError("Only BILLING_MODE=free_pilot is supported; paid billing is deferred")
        if self.DATABASE_SSLMODE not in ("", "disable", "allow", "prefer", "require", "verify-ca", "verify-full"):
            raise ConfigError("DATABASE_SSLMODE is not a valid libpq sslmode")
        if not 1 <= self.DATABASE_POOL_SIZE <= 50 or not 5 <= self.OPERATIONS_TICK_SECONDS <= 3600:
            raise ConfigError("Invalid database pool size or operations tick")
        if self.OPERATIONS_IN_PROCESS and not self.SUPPRESSION_JOURNAL:
            raise ConfigError("OPERATIONS_IN_PROCESS needs SUPPRESSION_JOURNAL")
        if self.PILOT_SIGNUP_CLOSES_AFTER:
            try:
                self.pilot_signup_close_date
            except ValueError:
                raise ConfigError("PILOT_SIGNUP_CLOSES_AFTER must be a date like 2027-03-31")
        if self.STATEMENT_IMPORT_ENABLED and self.is_production_like:
            if not self.PRIVATE_STORAGE_ROOT or self.STORAGE_KEYS_JSON.strip() in ("", "{}") or not self.STORAGE_ACTIVE_KEY:
                raise ConfigError("STATEMENT_IMPORT_ENABLED needs PRIVATE_STORAGE_ROOT, STORAGE_KEYS_JSON and STORAGE_ACTIVE_KEY")
            if self.SOURCE_RETENTION_DAYS > 30:
                raise ConfigError("STATEMENT_IMPORT_ENABLED needs SOURCE_RETENTION_DAYS of 30 or less")
        if self.is_production_like and self.SYNTHETIC_STATEMENTS_ENABLED:
            raise ConfigError("Synthetic statements cannot be enabled in production-like environments")
        weak = key.strip().lower() in _PLACEHOLDER_SECRETS or len(key) < MIN_SECRET_LENGTH
        if self.is_production_like:
            if weak:
                raise ConfigError(
                    "SECRET_KEY is missing, a known placeholder, or shorter than "
                    f"{MIN_SECRET_LENGTH} characters; refusing to start in APP_ENV={self.APP_ENV!r}."
                )
            if self.CORS_ORIGINS == ["*"]:
                raise ConfigError("CORS_ORIGINS must not be '*' in a production-like environment.")
            if self.DATABASE_URL.startswith("sqlite") and os.getenv("ALLOW_SQLITE_IN_PRODUCTION") != "1":
                raise ConfigError(
                    "SQLite is for local use only; set DATABASE_URL to PostgreSQL "
                    "(or ALLOW_SQLITE_IN_PRODUCTION=1 for a documented transitional deployment)."
                )
        elif weak:
            # Per-process ephemeral key: unguessable, never a shared constant.
            type(self).SECRET_KEY = secrets.token_urlsafe(48)
            type(self)._ephemeral_key = True

    _ephemeral_key = False


config = Config()
