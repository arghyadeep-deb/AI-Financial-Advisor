"""Ownership registry: future owners MUST register export and idempotent purge hooks.

No fallback exporter: unregistered tables fail coverage validation. Hooks participate
in the caller transaction and must never commit or send external requests.
"""
from dataclasses import dataclass
from typing import Callable
from sqlalchemy import inspect, MetaData, Table, select
from backend.models.models import Base

@dataclass(frozen=True)
class OwnedStore:
    name: str
    tables: frozenset[str]
    export: Callable
    purge: Callable
    purpose: str
    retention: str

_registry: dict[str, OwnedStore] = {}

def register_owned_store(store: OwnedStore):
    if store.name in _registry:
        raise ValueError("Store already registered")
    if not store.tables or not store.retention or not store.purpose:
        raise ValueError("Inventory metadata required")
    overlap = set().union(*(s.tables for s in _registry.values())) if _registry else set()
    if overlap & store.tables:
        raise ValueError("Table already owned")
    _registry[store.name] = store

def validate_coverage():
    covered = set().union(*(s.tables for s in _registry.values())) if _registry else set()
    missing = set(Base.metadata.tables) - covered - {"users", "login_throttle"}
    if missing:
        raise RuntimeError("Unregistered stores: " + ",".join(sorted(missing)))

def inventory(db=None):
    # Reflection includes rollback-only columns intentionally absent from ORM
    # models, so the privacy inventory does not silently omit legacy data.
    def fields(name):
        if db is not None:
            return [{'name': c['name'], 'type': str(c['type']), 'nullable': c['nullable']}
                    for c in inspect(db.connection()).get_columns(name)]
        return [{'name': c.name, 'type': str(c.type), 'nullable': c.nullable}
                for c in Base.metadata.tables[name].columns]
    return [{"store": s.name, "tables": sorted(s.tables), "purpose": s.purpose,
             "retention": s.retention,
             "processor": "local application; no external transmission authorized",
             "location": "configured business DB" if s.name != 'private_objects' else 'PRIVATE_STORAGE_ROOT',
             "access": "authenticated owner; restricted internal hooks",
             "fields": {name: fields(name)
                        for name in sorted(s.tables) if name in Base.metadata.tables}}
            for s in _registry.values()]

def register_database_store(name, models, purpose, before_purge=None):
    def export(db, owner):
        result = {}
        for model in models:
            table = Table(model.__tablename__, MetaData(), autoload_with=db.connection())
            columns = [c for c in table.columns if c.name not in {'token_hash'}]
            result[table.name] = [dict(row) for row in db.execute(
                select(*columns).where(table.c.user_id == owner)).mappings()]
        return result
    def purge(db, owner):
        if before_purge:
            before_purge(db, owner)
        for model in models:
            db.query(model).filter(model.user_id == owner).delete(synchronize_session=False)
    register_owned_store(OwnedStore(name, frozenset(m.__tablename__ for m in models), export, purge,
                                   purpose, "synthetic-only; production retention pending D03"))

from backend.models.models import (AuthSession, PasswordResetToken, FinancialProfile,
    FinancialState, ProfileRevision, Analysis, Thread, Message, ConsentRecord)
register_database_store("identity", [AuthSession, PasswordResetToken], "account security")
from backend.models.models import MfaCredential, MfaChallenge, MfaRecoveryCode
register_owned_store(OwnedStore('mfa', frozenset({'mfa_credentials', 'mfa_challenges', 'mfa_recovery_codes'}),
    lambda db, owner: {'mfa': {'enrolled': bool((m := db.get(MfaCredential, owner)) and m.enabled),
        'recovery_codes_remaining': db.query(MfaRecoveryCode).filter_by(user_id=owner, used_at=None).count()}},
    lambda db, owner: [db.query(model).filter_by(user_id=owner).delete(synchronize_session=False)
        for model in (MfaChallenge, MfaRecoveryCode, MfaCredential)],
    'optional account MFA; authentication secrets/hashes never exported',
    'pending setup 10 minutes; challenges 5 minutes; enrolled until disable or account purge'))
register_database_store("finance", [Analysis, ProfileRevision, FinancialState, FinancialProfile], "deterministic advice")
def _chat_scope(owner):
    from sqlalchemy import and_, or_, select
    return or_(Message.user_id == owner, and_(Message.user_id.is_(None),
        Message.thread_id.in_(select(Thread.id).where(Thread.user_id == owner))))


def _export_chat(db, owner):
    return {model.__tablename__: [{c.name: getattr(row, c.name) for c in inspect(model).columns}
            for row in db.query(model).filter(scope)]
            for model, scope in ((Message, _chat_scope(owner)), (Thread, Thread.user_id == owner))}


def _purge_chat(db, owner):
    # Legacy messages can have no user_id, but still belong to an owned thread.
    db.query(Message).filter(_chat_scope(owner)).delete(synchronize_session=False)
    db.query(Thread).filter_by(user_id=owner).delete(synchronize_session=False)


register_owned_store(OwnedStore('chat', frozenset({'messages', 'threads'}),
    _export_chat, _purge_chat, 'conversation history including legacy thread-owned messages',
    'synthetic-only; production retention pending D03'))
register_database_store("consent", [ConsentRecord], "processing choices")
from backend.models.models import WorkItem, NotificationPreference, DeliveryAttempt
from backend.models.models import MailMessage
register_owned_store(OwnedStore('mail', frozenset({'mail_messages'}),
    lambda db, owner: {'mail_messages': [{'id': m.id, 'template_id': m.template_id,
        'state': m.state, 'created_at': m.created_at} for m in db.query(MailMessage).filter_by(user_id=owner)]},
    lambda db, owner: db.query(MailMessage).filter_by(user_id=owner).delete(synchronize_session=False),
    'transactional mail; encrypted tokens excluded from exports', 'payload cleared on send/expiry; synthetic-only pending D03'))
register_database_store("queue", [WorkItem], "bounded background work")
register_database_store("notifications", [DeliveryAttempt, NotificationPreference], "in-app notices")
from backend.models.models import QuotaUsage
register_database_store("quotas", [QuotaUsage], "resource accounting")
from backend.models.models import PlanningRevision
register_database_store('planning', [PlanningRevision], 'versioned offline budgets, obligations, goals and debt assumptions')
from backend.models.models import AllocationPlan
register_database_store("allocation", [AllocationPlan], "hypothetical allocation scenarios (feature 007, gated off)")
from backend.models.models import PortfolioRevision
register_database_store('portfolio', [PortfolioRevision], 'confirmed dated holdings and suitability answers')
from backend.models.models import TaxRevision
register_database_store('tax', [TaxRevision], 'immutable synthetic salary evidence reviews and draft estimates')
from backend.models.models import HouseholdRevision
register_database_store('household_books', [HouseholdRevision], 'private declared net worth and protection books')
from backend.models.models import Household, HouseholdMembership, HouseholdGrant


def _purge_household_relationships(db, owner):
    from sqlalchemy import or_
    owned = [r.id for r in db.query(Household).filter_by(user_id=owner)]
    db.query(HouseholdGrant).filter(or_(HouseholdGrant.member_id == owner,
        HouseholdGrant.household_id.in_(owned))).delete(synchronize_session=False)
    db.query(HouseholdMembership).filter(or_(HouseholdMembership.member_id == owner,
        HouseholdMembership.household_id.in_(owned))).delete(synchronize_session=False)


def _export_household_relationships(db, owner):
    from sqlalchemy import or_
    result = {}
    for model in (HouseholdGrant, HouseholdMembership, Household):
        query = db.query(model)
        scope = model.user_id == owner
        if model is not Household:
            scope = or_(scope, model.member_id == owner)
        result[model.__tablename__] = [{c.name: getattr(row, c.name) for c in inspect(model).columns
            if c.name != 'token_hash'} for row in query.filter(scope)]
    return result


def _purge_household_store(db, owner):
    _purge_household_relationships(db, owner)
    for model in (HouseholdGrant, HouseholdMembership, Household):
        db.query(model).filter(model.user_id == owner).delete(synchronize_session=False)


register_owned_store(OwnedStore('household_sharing',
    frozenset({'household_grants', 'household_memberships', 'households'}),
    _export_household_relationships, _purge_household_store,
    'explicit read grants and expiring adult invitations',
    'synthetic-only; production retention pending D03'))
from backend.models.models import (StatementAccount, StatementDocument, StatementImport, StatementRow,
    LedgerEntry, LedgerEvidence, LedgerCorrection, LedgerLink, MonthlyReport)
_statement_models = [MonthlyReport, LedgerLink, LedgerCorrection, LedgerEvidence, LedgerEntry,
                     StatementRow, StatementImport, StatementDocument, StatementAccount]
def _purge_statement_sources(db, owner):
    documents = db.query(StatementDocument).filter_by(user_id=owner).all()
    if documents:
        from backend.finance.storage import configured_storage
        storage = configured_storage()  # unavailable keys/storage fail closed; deletion can resume
        for document in documents:
            storage.delete(owner, document.storage_key)
register_database_store("statements", _statement_models, "synthetic statement evidence and observed monthly facts",
                        before_purge=_purge_statement_sources)
from backend.models.models import PrivacyRequest


def _purge_export_files(db, owner):
    requests = db.query(PrivacyRequest).filter_by(user_id=owner).all()
    if requests:
        from backend.finance.storage import configured_storage
        storage = configured_storage()
        for request in requests:
            storage.delete(owner, request.storage_key)


register_database_store('privacy_requests', [PrivacyRequest], 'short-lived private export delivery',
                        before_purge=_purge_export_files)


def _export_private_objects(db, owner):
    """Original retained sources, including explicit unavailable/expired states.

    Export files are derived delivery copies and are not recursively exported.
    Orphan uploads have no accepted source record; purge still removes them.
    """
    import base64
    from backend.models.models import utcnow
    from backend.finance.storage import configured_storage
    result = []
    for document in db.query(StatementDocument).filter_by(user_id=owner):
        item = {'document_id': document.id, 'encoding': 'base64'}
        if document.expires_at <= utcnow():
            item['state'] = 'expired'
        else:
            try:
                item.update(state='available', content=base64.b64encode(
                    configured_storage().get(owner, document.storage_key)).decode('ascii'))
            except FileNotFoundError:
                item['state'] = 'unavailable'
        result.append(item)
    return {'sources': result}


def _purge_private_objects(db, owner):
    from backend.core.config import config
    from backend.finance.storage import configured_storage
    # Empty installations do not need keys, but a configured store must fail
    # closed if keys are unavailable. This also covers objects without DB rows.
    if config.PRIVATE_STORAGE_ROOT:
        configured_storage().purge_owner(owner)


register_owned_store(OwnedStore('private_objects', frozenset({'private_object_storage'}),
    _export_private_objects, _purge_private_objects,
    'retained original statement sources and short-lived export delivery copies',
    'source/export configuration; orphan objects purged on deletion; D03 pending'))

# Explicitly nonpersonal: deleting an owner must not reset the global spend cap.
register_owned_store(OwnedStore('operations', frozenset({'operational_counters'}),
    lambda db, owner: {}, lambda db, owner: None,
    'aggregate cost admission and worker liveness; no owner identifiers',
    'daily counters retained 7 days; current fixed worker timestamps overwritten'))

from backend.models.models import ManualCreditEntry
register_database_store("manual_credit", [ManualCreditEntry], "user-reported dated credit score (unverified)")
from backend.models.models import IntegrationConsent, IntegrationEvent, IntegrationOperation
register_database_store("integrations", [IntegrationConsent, IntegrationEvent, IntegrationOperation],
                        "consent records and external-operation state (test-only adapter; no live provider)")
from backend.models.models import SupportGrant, SupportAccessLog
register_database_store("support", [SupportGrant, SupportAccessLog],
                        "support access grants and the audit trail of support lookups")
