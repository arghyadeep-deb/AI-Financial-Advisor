from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer,
    JSON, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def utcnow() -> datetime:
    """Naive UTC timestamp (column type is DateTime without timezone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id              = Column(Integer,  primary_key=True, index=True)
    email           = Column(String,   unique=True, index=True, nullable=False)
    full_name       = Column(String,   nullable=False)
    # Argon2id PHC string for scheme "argon2id"; hex HMAC digest for the
    # legacy scheme, which is rehashed on first successful login.
    hashed_password = Column(String,   nullable=False)
    password_scheme = Column(String,   nullable=False, default="argon2id",
                             server_default="legacy_hmac_sha256")
    password_changed_at = Column(DateTime, nullable=True)
    is_active       = Column(Boolean,  default=True)
    created_at      = Column(DateTime, default=utcnow)
    # Signup self-declaration; NULL for accounts created before it was collected.
    adult_declared_at = Column(DateTime, nullable=True)
    adult_statement_version = Column(String(40), nullable=True)
    adult_assurance = Column(String(30), nullable=True)

    profile         = relationship("FinancialProfile", back_populates="user", uselist=False)
    financial_state = relationship("FinancialState",   back_populates="user", uselist=False)
    threads         = relationship("Thread",           back_populates="user")


class AuthSession(Base):
    """Server-side session record so tokens can be revoked (F001-FR09)."""
    __tablename__ = "auth_sessions"

    id             = Column(String(36), primary_key=True)          # embedded as `sid` claim
    user_id        = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at     = Column(DateTime, default=utcnow, nullable=False)
    expires_at     = Column(DateTime, nullable=False)
    revoked_at     = Column(DateTime, nullable=True)
    revoked_reason = Column(String(40), nullable=True)
    mfa_verified = Column(Boolean, nullable=False, default=False, server_default='0')


class MfaCredential(Base):
    __tablename__ = 'mfa_credentials'
    user_id = Column(Integer, ForeignKey('users.id'), primary_key=True)
    encrypted_secret = Column(Text, nullable=False)
    generation = Column(String(36), nullable=False)
    enabled = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime, nullable=False)
    last_step = Column(BigInteger, nullable=False, default=-1)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class MfaChallenge(Base):
    __tablename__ = 'mfa_challenges'
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    generation = Column(String(36), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)


class MfaRecoveryCode(Base):
    __tablename__ = 'mfa_recovery_codes'
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)


class PasswordResetToken(Base):
    """Single-use recovery token.  Only a SHA-256 digest is stored."""
    __tablename__ = "password_reset_tokens"

    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at    = Column(DateTime, nullable=True)


class LoginThrottle(Base):
    """Failed-login counters keyed by a digest of the normalised email.

    Unknown emails are tracked identically so responses and timing do not
    reveal whether an account exists.
    """
    __tablename__ = "login_throttle"

    key          = Column(String(64), primary_key=True)
    failures     = Column(Integer, nullable=False, default=0)
    window_start = Column(DateTime, nullable=False, default=utcnow)
    locked_until = Column(DateTime, nullable=True)


class FinancialProfile(Base):
    __tablename__ = "financial_profiles"

    id                   = Column(Integer,  primary_key=True, index=True)
    user_id              = Column(Integer,  ForeignKey("users.id"), unique=True)
    age                  = Column(Integer)
    # Legacy float columns are kept for rollback compatibility and are written
    # ONLY by ProfileService, derived from the *_paise columns below.
    monthly_income       = Column(Float)
    monthly_expenses     = Column(Float)
    existing_savings     = Column(Float,   default=0)
    existing_investments = Column(Float,   default=0)
    existing_debts       = Column(Float,   default=0)
    risk_tolerance       = Column(String)
    investment_horizon   = Column(String)
    financial_goals      = Column(JSON)
    employment_type      = Column(String)
    credit_score         = Column(Integer)
    credit_score_source  = Column(String(24), nullable=True)   # user | legacy_unverified
    monthly_credit_spend = Column(Float,   default=0)
    top_spend_categories = Column(JSON)

    # Canonical exact money (integer paise).  Nullable only for rows that have
    # not yet been migrated; ProfileService treats NULL as "unknown".
    monthly_income_paise        = Column(BigInteger, nullable=True)
    monthly_expenses_paise      = Column(BigInteger, nullable=True)
    existing_savings_paise      = Column(BigInteger, nullable=True)
    existing_investments_paise  = Column(BigInteger, nullable=True)
    existing_debts_paise        = Column(BigInteger, nullable=True)     # debt BALANCE
    monthly_debt_payment_paise  = Column(BigInteger, nullable=True)     # distinct from balance; NULL = not declared
    monthly_credit_spend_paise  = Column(BigInteger, nullable=True)

    revision       = Column(Integer, nullable=False, default=1, server_default="1")
    schema_version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at     = Column(DateTime, default=utcnow)
    updated_at     = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profile")


class ProfileRevision(Base):
    """Immutable copy of the profile inputs at each revision."""
    __tablename__ = "profile_revisions"
    __table_args__ = (UniqueConstraint("user_id", "revision", name="uq_profile_revision"),)

    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    revision   = Column(Integer, nullable=False)
    snapshot   = Column(JSON, nullable=False)       # paise ints + enums, no floats
    source     = Column(String(24), nullable=False, default="user_edit")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class FinancialState(Base):
    __tablename__ = "financial_state"

    id                   = Column(Integer,  primary_key=True, index=True)
    user_id              = Column(Integer,  ForeignKey("users.id"), unique=True)
    health_score         = Column(Float,    default=0)
    # Legacy: held a *projected* corpus.  Never populated with projections any
    # more; observed holdings are only what the user declared (see FR-004).
    portfolio_value      = Column(Float,    default=0)
    monthly_savings_rate = Column(Float,    default=0)
    last_recommendations = Column(JSON)             # legacy cache, no longer read
    last_updated         = Column(DateTime, default=utcnow)
    # Additive (FR-002 / FR-004)
    health_score_known         = Column(Boolean, nullable=True)
    health_score_revision      = Column(Integer, nullable=True)

    user = relationship("User", back_populates="financial_state")


class Analysis(Base):
    """One analysis run: owner, kind, status, input revision, provenance."""
    __tablename__ = "analyses"
    __table_args__ = (Index("ix_analyses_user_kind_completed", "user_id", "kind", "completed_at"),)

    id               = Column(String(36), primary_key=True)
    user_id          = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    kind             = Column(String(24), nullable=False)
    # running | complete | degraded | partial | failed | superseded
    status           = Column(String(16), nullable=False)
    profile_revision = Column(Integer, nullable=False)
    rule_version     = Column(String(24), nullable=False)
    is_scenario      = Column(Boolean, nullable=False, default=False, server_default="0")
    started_at       = Column(DateTime, default=utcnow, nullable=False)
    completed_at     = Column(DateTime, nullable=True)
    snapshot         = Column(JSON)                 # canonical finance snapshot used
    results          = Column(JSON)
    errors           = Column(JSON)
    section_status   = Column(JSON)                 # per-section provenance (llm | fallback | deterministic)


class AllocationPlan(Base):
    """Append-only scenario evidence; never an executable/public proposal."""
    __tablename__ = "allocation_plans"

    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    profile_revision = Column(Integer, nullable=False)
    suitability_revision = Column(Integer, nullable=False)
    input_snapshot = Column(JSON, nullable=False)
    result = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Thread(Base):
    __tablename__ = "threads"

    id          = Column(Integer,  primary_key=True, index=True)
    user_id     = Column(Integer,  ForeignKey("users.id"))
    user_name   = Column(String,   nullable=True)
    user_email  = Column(String,   nullable=True)
    title       = Column(String)
    thread_type = Column(String)
    created_at  = Column(DateTime, default=utcnow)

    user     = relationship("User",    back_populates="threads")
    messages = relationship("Message", back_populates="thread")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        # One logical user turn per client-supplied id within a thread (FR-007).
        UniqueConstraint("thread_id", "client_message_id", "role", name="uq_message_client_id"),
        # ...and one user message per owner + client id across threads (retried first message; migration 0003).
        Index("uq_messages_owner_client_id", "user_id", "client_message_id", unique=True,
              sqlite_where=text("role = 'user' AND client_message_id IS NOT NULL"),
              postgresql_where=text("role = 'user' AND client_message_id IS NOT NULL")),
    )

    id         = Column(Integer,  primary_key=True, index=True)
    thread_id  = Column(Integer,  ForeignKey("threads.id"))
    user_id    = Column(Integer,  ForeignKey("users.id"), nullable=True)
    user_name  = Column(String,   nullable=True)
    role       = Column(String)
    content    = Column(Text)
    extra_data = Column(JSON)
    client_message_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    thread = relationship("Thread", back_populates="messages")

    @property
    def figures_used(self):
        return (self.extra_data or {}).get('figures_used', [])

    @property
    def reply_source(self):
        return (self.extra_data or {}).get('reply_source', 'unknown')


class ConsentRecord(Base):
    """Append-only choices; latest id is authoritative, including withdrawal.

    No row for a purpose means never_chosen; false is an explicit denial.
    """
    __tablename__ = "consent_records"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    purpose = Column(String(40), nullable=False)
    granted = Column(Boolean, nullable=False)
    notice_version = Column(String(40), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

class WorkItem(Base):
    """Transactional outbox and leased work in one row; metadata only."""
    __tablename__ = "work_items"
    __table_args__ = (UniqueConstraint("user_id", "event_key", name="uq_work_owner_event"),)
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    event_key = Column(String(100), nullable=False)
    kind = Column(String(40), nullable=False)
    consent_purpose = Column(String(40), nullable=True)
    state = Column(String(20), nullable=False, default="queued")
    fence = Column(Integer, nullable=False, default=0)
    attempts = Column(Integer, nullable=False, default=0)
    available_at = Column(DateTime, nullable=False, default=utcnow)
    lease_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

class NotificationPreference(Base):
    __tablename__ = "notification_preferences"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    enabled = Column(Boolean, nullable=False, default=True)
    categories = Column(JSON, nullable=False, default=lambda: ["report_ready", "reminder"])
    quiet_start = Column(Integer, nullable=True)
    quiet_end = Column(Integer, nullable=True)
    email_enabled = Column(Boolean, nullable=False, default=False, server_default='0')
    verified_email_hash = Column(String(64), nullable=True)

class DeliveryAttempt(Base):
    __tablename__ = "delivery_attempts"
    __table_args__ = (UniqueConstraint("user_id", "event_key", name="uq_delivery_owner_event"),)
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    event_key = Column(String(100), nullable=False)
    category = Column(String(40), nullable=False)
    state = Column(String(20), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

class QuotaUsage(Base):
    __tablename__ = "quota_usage"
    __table_args__ = (UniqueConstraint("user_id", "resource", "period", name="uq_quota_bucket"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    resource = Column(String(40), nullable=False)
    period = Column(String(10), nullable=False)
    used = Column(BigInteger, nullable=False, default=0)


class MailMessage(Base):
    """Encrypted payload; scheduling/retries belong exclusively to WorkItem."""
    __tablename__ = 'mail_messages'
    id = Column(String(36), ForeignKey('work_items.id'), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    template_id = Column(String(40), nullable=False)
    payload = Column(Text, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    first_attempt_at = Column(DateTime, nullable=True)
    state = Column(String(24), nullable=False, default='queued')
    source_event = Column(String(100), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class StatementAccount(Base):
    __tablename__ = "statement_accounts"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    label = Column(String(80), nullable=False)
    token = Column(String(40), nullable=False)
    account_type = Column(String(20), nullable=False, default="synthetic_debit")
    revision = Column(Integer, nullable=False, default=0)
    link_revision = Column(Integer, nullable=False, default=0)
    __table_args__ = (UniqueConstraint("user_id", "token", name="uq_statement_account_token"),)


class StatementDocument(Base):
    __tablename__ = "statement_documents"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("statement_accounts.id"), nullable=False)
    digest = Column(String(64), nullable=False)
    storage_key = Column(String(36), nullable=False)
    size = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    expires_at = Column(DateTime, nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "account_id", "digest", name="uq_statement_digest"),)


class StatementImport(Base):
    __tablename__ = "statement_imports"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("statement_accounts.id"), nullable=False)
    document_id = Column(String(36), ForeignKey("statement_documents.id"), nullable=False)
    work_id = Column(String(36), nullable=False)  # opaque reference to shared queue (purged independently)
    generation = Column(Integer, nullable=False, default=1)
    revision = Column(Integer, nullable=False, default=0)
    state = Column(String(24), nullable=False, default="queued")
    parser_version = Column(String(40), nullable=False, default="synthetic.v1")
    checkpoint = Column(String(24), nullable=False, default="stored")
    error_code = Column(String(40), nullable=True)
    start_date = Column(String(10), nullable=True)
    end_date = Column(String(10), nullable=True)
    opening_paise = Column(BigInteger, nullable=True)
    closing_paise = Column(BigInteger, nullable=True)
    difference_paise = Column(BigInteger, nullable=True)
    business_commit_id = Column(String(36), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint("document_id", "generation", name="uq_statement_generation"),)


class StatementRow(Base):
    __tablename__ = "statement_rows"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    import_id = Column(String(36), ForeignKey("statement_imports.id"), nullable=False)
    ordinal = Column(Integer, nullable=False)
    posting_date = Column(String(10), nullable=False)
    amount_paise = Column(BigInteger, nullable=False)
    description = Column(String(200), nullable=False)
    reference = Column(String(80), nullable=True)
    category = Column(String(32), nullable=False)
    __table_args__ = (UniqueConstraint("import_id", "ordinal", name="uq_statement_row"),)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("statement_accounts.id"), nullable=False)
    posting_date = Column(String(10), nullable=False)
    amount_paise = Column(BigInteger, nullable=False)
    origin = Column(String(16), nullable=False, default='bank', server_default='bank')
    description = Column(String(200), nullable=False)
    reference = Column(String(80), nullable=True)
    components = Column(JSON, nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    revision = Column(Integer, nullable=False, default=1)


class LedgerEvidence(Base):
    __tablename__ = "ledger_evidence"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    entry_id = Column(String(36), ForeignKey("ledger_entries.id"), nullable=False)
    row_id = Column(String(36), ForeignKey("statement_rows.id"), nullable=False)
    import_id = Column(String(36), ForeignKey("statement_imports.id"), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    __table_args__ = (UniqueConstraint("row_id", name="uq_ledger_evidence_row"),)


class LedgerCorrection(Base):
    __tablename__ = "ledger_corrections"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    account_id = Column(String(36), ForeignKey("statement_accounts.id"), nullable=False)
    target_id = Column(String(36), nullable=False)
    operation_key = Column(String(64), nullable=False)
    payload = Column(JSON, nullable=False)
    before = Column(JSON, nullable=False)
    after = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint("user_id", "operation_key", name="uq_ledger_operation"),)


class LedgerLink(Base):
    __tablename__ = "ledger_links"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    left_id = Column(String(36), ForeignKey("ledger_entries.id"), nullable=False)
    right_id = Column(String(36), ForeignKey("ledger_entries.id"), nullable=False)
    kind = Column(String(24), nullable=False)
    amount_paise = Column(BigInteger, nullable=False)
    active = Column(Boolean, nullable=False, default=True)


class MonthlyReport(Base):
    __tablename__ = "monthly_reports"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False)
    rule_version = Column(String(24), nullable=False)
    vector = Column(JSON, nullable=False)
    snapshot = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class PrivacyRequest(Base):
    """Private expiring export delivery metadata; content lives encrypted outside DB."""
    __tablename__ = 'privacy_requests'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    kind = Column(String(20), nullable=False)
    state = Column(String(24), nullable=False)
    storage_key = Column(String(36), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    expires_at = Column(DateTime, nullable=False)


class PlanningRevision(Base):
    """Typed planning documents are append-only; resource identity survives edits/archive."""
    __tablename__ = 'planning_revisions'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    kind = Column(String(24), nullable=False)
    resource_id = Column(String(36), nullable=False)
    revision = Column(Integer, nullable=False)
    operation_key = Column(String(64), nullable=False)
    request = Column(JSON, nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint('user_id', 'resource_id', 'revision', name='uq_planning_revision'),
        UniqueConstraint('user_id', 'operation_key', name='uq_planning_operation'))


class OperationalCounter(Base):
    """Aggregate counters/worker liveness only: no owners, payloads or identifiers."""
    __tablename__ = 'operational_counters'
    key = Column(String(40), primary_key=True)
    period = Column(String(10), primary_key=True)
    used = Column(BigInteger, nullable=False, default=0)
    updated_at = Column(DateTime, nullable=False, default=utcnow)


class HouseholdRevision(Base):
    """Private immutable observation books; never authoritative planning capacity."""
    __tablename__ = 'household_revisions'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    kind = Column(String(24), nullable=False)
    revision = Column(Integer, nullable=False)
    operation_key = Column(String(64), nullable=False)
    request = Column(JSON, nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint('user_id', 'kind', 'revision', name='uq_household_revision'),
        UniqueConstraint('user_id', 'operation_key', name='uq_household_operation'))


class Household(Base):
    __tablename__ = 'households'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    label = Column(String(80), nullable=False)
    adult_declared_at = Column(DateTime, nullable=True)
    adult_statement_version = Column(String(40), nullable=True)
    adult_assurance = Column(String(20), nullable=True)
    revision = Column(Integer, nullable=False, default=1)


class HouseholdMembership(Base):
    __tablename__ = 'household_memberships'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    household_id = Column(String(36), ForeignKey('households.id'), nullable=False)
    member_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    token_hash = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    state = Column(String(20), nullable=False, default='invited')
    adult_declared_at = Column(DateTime, nullable=True)
    adult_statement_version = Column(String(40), nullable=True)
    adult_assurance = Column(String(20), nullable=True)
    revision = Column(Integer, nullable=False, default=1)
    __table_args__ = (UniqueConstraint('household_id', 'member_id', name='uq_household_member'),)


class HouseholdGrant(Base):
    __tablename__ = 'household_grants'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    household_id = Column(String(36), ForeignKey('households.id'), nullable=False)
    member_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    view = Column(String(24), nullable=False)
    resource = Column(String(80), nullable=True)
    permissions = Column(JSON, nullable=False, default=list)
    revision = Column(Integer, nullable=False, default=1)
    granted = Column(Boolean, nullable=False)
    __table_args__ = (UniqueConstraint('household_id', 'user_id', 'member_id', 'view', 'resource', name='uq_household_grant'),)


class PortfolioRevision(Base):
    """Full confirmed holdings book or suitability answers, retained immutably."""
    __tablename__ = 'portfolio_revisions'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    kind = Column(String(24), nullable=False)
    revision = Column(Integer, nullable=False)
    operation_key = Column(String(64), nullable=False)
    request = Column(JSON, nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint('user_id', 'kind', 'revision', name='uq_portfolio_revision'),
        UniqueConstraint('user_id', 'operation_key', name='uq_portfolio_operation'))


class TaxRevision(Base):
    """Immutable synthetic case, evidence review or draft; private owner store."""
    __tablename__ = 'tax_revisions'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    case_id = Column(String(36), nullable=False)
    kind = Column(String(24), nullable=False)
    revision = Column(Integer, nullable=False)
    operation_key = Column(String(64), nullable=False)
    request = Column(JSON, nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint('user_id', 'case_id', 'kind', 'revision', name='uq_tax_revision'),
        UniqueConstraint('user_id', 'operation_key', name='uq_tax_operation'))


class ManualCreditEntry(Base):
    """User-reported credit score with an as-of date. Never fetched, never verified."""
    __tablename__ = 'manual_credit_entries'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    score = Column(Integer, nullable=True)            # None = the user does not know it; stays unknown
    bureau_label = Column(String(40), nullable=True)  # free text label, not a verified bureau
    as_of = Column(DateTime, nullable=False)
    source = Column(String(20), nullable=False, default='user_reported')
    details = Column(JSON, nullable=True)  # dated manual evidence; legacy rows remain unknown
    created_at = Column(DateTime, nullable=False, default=utcnow)


class IntegrationConsent(Base):
    """Consent for one provider/account. Revision changes on every grant, revoke or scope change."""
    __tablename__ = 'integration_consents'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    provider = Column(String(40), nullable=False)
    account_id = Column(String(36), nullable=False)
    scopes = Column(JSON, nullable=False, default=list)
    state = Column(String(12), nullable=False, default='active')   # active | revoked
    revision = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    revoked_at = Column(DateTime, nullable=True)


class IntegrationEvent(Base):
    """One provider transaction id, seen once per user. Replays and overlaps are dropped here."""
    __tablename__ = 'integration_events'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    provider = Column(String(40), nullable=False)
    event_id = Column(String(80), nullable=False)
    consent_id = Column(String(36), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint('user_id', 'provider', 'event_id', name='uq_integration_event'),)


class IntegrationOperation(Base):
    """An external action with its own idempotency key. `unknown` is reconciled, never resubmitted."""
    __tablename__ = 'integration_operations'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    consent_id = Column(String(36), nullable=False)
    kind = Column(String(40), nullable=False)
    idempotency_key = Column(String(64), nullable=False)
    state = Column(String(12), nullable=False, default='submitting')  # submitting|submitted|unknown|confirmed|failed
    attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint('user_id', 'idempotency_key', name='uq_integration_operation_key'),)


class SupportGrant(Base):
    """User-issued, time-limited permission for support to read ONE of their source documents."""
    __tablename__ = 'support_grants'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    document_id = Column(String(36), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class SupportAccessLog(Base):
    """Every support lookup or read. user_id is the data owner when known, so the owner can see it."""
    __tablename__ = 'support_access_log'
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)
    operator = Column(String(80), nullable=False)
    action = Column(String(30), nullable=False)
    target = Column(String(80), nullable=False)
    reason = Column(String(200), nullable=False)
    outcome = Column(String(20), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
