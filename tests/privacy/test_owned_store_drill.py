"""Real migrated stores, two fictional owners, no mocked export/purge hooks."""
import base64
import json
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, inspect, select, text
from sqlalchemy.orm import Session

from backend.core import owned_stores
from backend.core.config import config
from backend.finance.storage import configured_storage
from backend.models.models import Base, User, StatementDocument, utcnow
from backend.services.privacy.lifecycle import SuppressionJournal, delete_owned, export_owned, resume_delete
from backend.services.profile_onboarding_service import ProfileOnboardingProgress  # noqa: F401
from tests.test_stage_b import signup
from tests.test_stage_c_statements import synthetic_config  # noqa: F401


def seed_tables(db, owner):
    """One schema-valid row per real owner table, preserving actual FK links.

    These are storage fixtures, not claims of domain-valid financial advice.
    Foreign keys stay enabled; every new owned table enters this drill.
    """
    rows = {'users': {'id': owner}}
    for table in Base.metadata.sorted_tables:
        if table.name == 'users' or 'user_id' not in table.c:
            continue
        values = {}
        for column in table.c:
            if column.name == 'user_id':
                values[column.name] = owner
            elif column.foreign_keys:
                target = next(iter(column.foreign_keys)).column
                values[column.name] = rows[target.table.name][target.name]
            elif column.nullable and not column.primary_key:
                continue
            elif column.default is not None or column.server_default is not None:
                continue
            elif isinstance(column.type, Boolean):
                values[column.name] = True
            elif isinstance(column.type, Integer):
                values[column.name] = 1 if not column.primary_key else owner * 10000
            elif isinstance(column.type, DateTime):
                values[column.name] = utcnow() + timedelta(hours=1)
            elif isinstance(column.type, JSON):
                values[column.name] = {'synthetic_owner': owner}
            elif isinstance(column.type, Float):
                values[column.name] = 1.0
            else:
                values[column.name] = str(uuid4())[:column.type.length] if column.type.length else str(uuid4())
        result = db.execute(table.insert().values(**values))
        keys = dict(zip((c.name for c in table.primary_key), result.inserted_primary_key))
        rows[table.name] = dict(db.execute(select(table).filter_by(**keys)).mappings().one())
    db.commit()
    return rows


def test_every_real_store_exports_purges_and_preserves_other_owner(db_engine, tmp_path):
    owned_stores.validate_coverage()
    assert set(inspect(db_engine).get_table_names()) - {'alembic_version'} == set(Base.metadata.tables)
    journal = SuppressionJournal(tmp_path / 'independent-journal.db')
    with Session(db_engine) as db:
        catalog = owned_stores.inventory(db)
        assert {item['store'] for item in catalog} == set(owned_stores._registry)
        for item in catalog:
            assert all(item[key] for key in ('purpose', 'retention', 'processor', 'location', 'access'))
            for table, fields in item['fields'].items():
                assert {c['name'] for c in fields} == {c['name'] for c in inspect(db_engine).get_columns(table)}
        a, b = signup(db), signup(db, 'survivor')
        a_id, b_id = a.id, b.id
        # Signup already created sessions: clear only to make row counts exact.
        from backend.models.models import AuthSession
        db.query(AuthSession).delete()
        a_rows, b_rows = seed_tables(db, a_id), seed_tables(db, b_id)
        db.execute(text('UPDATE financial_state SET legacy_projected_value=123.45 WHERE user_id=:owner'), {'owner': a_id})
        db.commit()
        storage = configured_storage()
        for owner, rows in ((a_id, a_rows), (b_id, b_rows)):
            storage.put(owner, rows['statement_documents']['storage_key'], b'fictional source ' + str(owner).encode())
            storage.put(owner, rows['privacy_requests']['storage_key'], b'fictional derived export')
        orphan, temporary = str(uuid4()), str(uuid4())
        storage.put(a_id, orphan, b'fictional interrupted upload')
        temp = storage.root / str(a_id) / (temporary + '.tmp')
        temp.write_bytes(b'fictional interrupted ciphertext')
        before = export_owned(db, b, 'Safe-fictional-pass-987')
        exported = export_owned(db, a, 'Safe-fictional-pass-987')
        assert set(exported['stores']) == set(owned_stores._registry)
        for name, store in owned_stores._registry.items():
            if name in {'mfa', 'operations', 'private_objects'}:
                continue
            for table in store.tables:
                assert len(exported['stores'][name][table]) == 1, table
                exported_row = exported['stores'][name][table][0]
                assert exported_row['id'] == a_rows[table]['id'] if 'id' in exported_row else exported_row['user_id'] == a_id
        source = exported['stores']['private_objects']['sources'][0]
        assert base64.b64decode(source['content']) == b'fictional source ' + str(a_id).encode()
        assert 'encrypted_secret' not in json.dumps(exported, default=str)
        assert 'token_hash' not in json.dumps(exported, default=str)
        assert exported['stores']['finance']['financial_state'][0]['legacy_projected_value'] == 123.45
        assert delete_owned(db, a, 'Safe-fictional-pass-987', journal)['status'] == 'live_complete'
        resume_delete(db, a_id, journal)  # all hooks must be idempotent
        for table in Base.metadata.tables.values():
            if 'user_id' in table.c:
                assert not db.execute(select(table).where(table.c.user_id == a_id)).first(), table.name
                assert len(db.execute(select(table).where(table.c.user_id == b_id)).all()) == 1, table.name
        assert not (storage.root / str(a_id)).exists()
        assert export_owned(db, b, 'Safe-fictional-pass-987') == before
        assert not db.get(User, a_id).is_active


def test_source_export_expired_missing_and_corrupt_are_distinct(db_engine):
    with Session(db_engine) as db:
        owner = signup(db)
        rows = seed_tables(db, owner.id)
        document = db.get(StatementDocument, rows['statement_documents']['id'])
        hook = owned_stores._registry['private_objects'].export
        assert hook(db, owner.id)['sources'][0]['state'] == 'unavailable'
        storage = configured_storage()
        storage.put(owner.id, document.storage_key, b'fictional')
        storage.path(owner.id, document.storage_key).write_bytes(b'v1\nbroken-ciphertext')
        with pytest.raises(ValueError):
            hook(db, owner.id)
        document.expires_at = utcnow() - timedelta(seconds=1)
        assert hook(db, owner.id)['sources'][0]['state'] == 'expired'


def test_restore_refuses_journal_as_source_or_destination(tmp_path):
    from deployment.recovery import restore
    journal = SuppressionJournal(tmp_path / 'independent.db')
    with pytest.raises(ValueError, match='outside restore set'):
        restore(journal.path, tmp_path / 'restore.db', journal)
    with pytest.raises(ValueError, match='outside restore set'):
        restore(tmp_path / 'backup.db', journal.path, journal)
    assert not (tmp_path / 'restore.db').exists()


def test_legacy_thread_messages_export_and_delete(db_engine, tmp_path):
    from backend.models.models import Message, Thread
    with Session(db_engine) as db:
        a, b = signup(db), signup(db, 'legacy-survivor')
        thread = Thread(user_id=a.id, title='fictional old thread')
        survivor = Thread(user_id=b.id, title='fictional survivor')
        db.add_all([thread, survivor])
        db.flush()
        db.add_all([Message(thread_id=thread.id, user_id=None, content='fictional legacy'),
                    Message(thread_id=survivor.id, user_id=None, content='fictional preserved')])
        db.commit()
        data = export_owned(db, a, 'Safe-fictional-pass-987')
        assert [r['content'] for r in data['stores']['chat']['messages']] == ['fictional legacy']
        journal = SuppressionJournal(tmp_path / 'journal.db')
        delete_owned(db, a, 'Safe-fictional-pass-987', journal)
        assert [m.content for m in db.query(Message)] == ['fictional preserved']


def test_unexpected_storage_directory_fails_deletion_and_resumes(db_engine, tmp_path):
    journal = SuppressionJournal(tmp_path / 'journal.db')
    with Session(db_engine) as db:
        a = signup(db)
        owner = a.id
        storage = configured_storage()
        storage.put(owner, str(uuid4()), b'fictional orphan')
        unexpected = storage.root / str(owner) / 'unexpected-directory'
        unexpected.mkdir()
        with pytest.raises(ValueError, match='Unsafe private object'):
            delete_owned(db, a, 'Safe-fictional-pass-987', journal)
        assert journal.contains(owner) and not db.get(User, owner).is_active
        assert journal.pending_owners() == [owner]
        unexpected.rmdir()
        resume_delete(db, owner, journal)
        assert journal.pending_owners() == []
        assert not (storage.root / str(owner)).exists()


def test_restore_suppression_purges_objects_even_when_user_row_is_absent(db_engine, tmp_path):
    journal = SuppressionJournal(tmp_path / 'journal.db')
    owner = 987654
    storage = configured_storage()
    storage.put(owner, str(uuid4()), b'fictional restored orphan')
    journal.suppress(owner)
    with Session(db_engine) as db:
        assert db.get(User, owner) is None
        resume_delete(db, owner, journal)
    assert not (storage.root / str(owner)).exists()
    assert journal.pending_owners() == []


def test_export_snapshot_cannot_create_delivery_after_concurrent_deletion(db_engine, tmp_path, monkeypatch):
    from backend.services.privacy import exports
    from backend.models.models import PrivacyRequest
    from fastapi import HTTPException
    journal = SuppressionJournal(tmp_path / 'journal.db')
    with Session(db_engine) as db:
        owner = signup(db)
        owner_id = owner.id
        real_export = exports.export_owned

        def delete_between_snapshot_and_delivery(*args):
            snapshot = real_export(*args)
            with Session(db_engine) as concurrent:
                delete_owned(concurrent, concurrent.get(User, owner_id), 'Safe-fictional-pass-987', journal)
            return snapshot

        monkeypatch.setattr(exports, 'export_owned', delete_between_snapshot_and_delivery)
        with pytest.raises(HTTPException) as error:
            exports.create(db, owner, 'Safe-fictional-pass-987')
        assert error.value.status_code == 409
        assert db.query(PrivacyRequest).filter_by(user_id=owner_id).count() == 0
        assert not (configured_storage().root / str(owner_id)).exists()
