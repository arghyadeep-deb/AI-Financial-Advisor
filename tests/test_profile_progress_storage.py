"""Migration, privacy and lost-update evidence, using disposable synthetic DBs."""
import pytest
from alembic import command
from sqlalchemy import inspect, text

from backend.core.migrations_runner import _alembic_cfg, migrate
from backend.core.owned_stores import _registry, validate_coverage
from backend.models.models import User
from backend.schemas.profile import OnboardingProgressRequest
from backend.services.profile_onboarding_service import (
    ProfileOnboardingProgress, ProfileOnboardingService,
)


def synthetic_user(db, number):
    row = User(email=f"progress-{number}@example.com", full_name="Synthetic Progress",
               hashed_password="!synthetic-test-only", is_active=True)
    db.add(row)
    db.commit()
    return row.id


def progress(expected=0, **values):
    return OnboardingProgressRequest(schema_version=1, expected_revision=expected, **values)


def test_onboarding_migration_preserves_existing_profiles_and_refuses_lossy_downgrade(tmp_path):
    url = "sqlite:///" + (tmp_path / "migration.db").as_posix()
    migrate(url, target="0231")
    from sqlalchemy import create_engine
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO users (id,email,full_name,hashed_password,is_active) "
                                "VALUES (1,'migration@example.com','Synthetic Migration','!test',1)"))
        connection.execute(text("INSERT INTO financial_profiles "
                                "(user_id,monthly_credit_spend_paise) VALUES (1,0)"))
    migrate(url)
    with engine.begin() as connection:
        assert connection.execute(text("SELECT monthly_credit_spend_paise FROM financial_profiles")).scalar_one() == 0
        assert connection.execute(text("SELECT COUNT(*) FROM profile_onboarding_progress")).scalar_one() == 0
    command.downgrade(_alembic_cfg(url), "0231")
    assert "profile_onboarding_progress" not in inspect(engine).get_table_names()
    migrate(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO profile_onboarding_progress "
                                "(user_id,schema_version,revision,progress,updated_at) "
                                "VALUES (1,1,1,'{}','2026-11-09 00:00:00')"))
    with pytest.raises(RuntimeError, match="Saved onboarding progress exists"):
        command.downgrade(_alembic_cfg(url), "0231")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM profile_onboarding_progress")).scalar_one() == 1
    engine.dispose()


def test_onboarding_progress_has_owner_scoped_export_and_idempotent_purge(db_engine):
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        first, second = synthetic_user(db, 1), synthetic_user(db, 2)
        ProfileOnboardingService(db).save(first, progress(skipped_optional_sections=["credit"]))
        ProfileOnboardingService(db).save(second, progress(completed_optional_sections=["goals"]))
        validate_coverage()
        store = _registry["profile_onboarding"]
        exported = store.export(db, first)["profile_onboarding_progress"]
        assert len(exported) == 1 and exported[0]["user_id"] == first
        assert exported[0]["progress"]["skipped_optional_sections"] == ["credit"]
        store.purge(db, first)
        store.purge(db, first)
        db.commit()
        assert db.get(ProfileOnboardingProgress, first) is None
        assert db.get(ProfileOnboardingProgress, second).revision == 1


def test_onboarding_cas_rejects_a_session_that_read_an_old_revision(db_engine):
    from fastapi import HTTPException
    from sqlalchemy.orm import Session
    with Session(db_engine) as setup:
        owner = synthetic_user(setup, 1)
        ProfileOnboardingService(setup).save(owner, progress())
    with Session(db_engine, expire_on_commit=False) as older, Session(db_engine) as newer:
        stale_row = older.get(ProfileOnboardingProgress, owner)
        older.commit()  # retain the stale identity map without a SQLite read lock
        ProfileOnboardingService(newer).save(owner, progress(1, skipped_optional_sections=["credit"]))
        assert stale_row.revision == 1
        with pytest.raises(HTTPException) as conflict:
            ProfileOnboardingService(older).save(owner, progress(1, completed_optional_sections=["goals"]))
        assert conflict.value.status_code == 409
        assert conflict.value.detail["current_revision"] == 2
        assert ProfileOnboardingService(newer).get(owner)["skipped_optional_sections"] == ["credit"]


def test_onboarding_first_insert_race_returns_revision_conflict(db_engine, monkeypatch):
    from fastapi import HTTPException
    from sqlalchemy.orm import Session
    with Session(db_engine) as setup:
        owner = synthetic_user(setup, 1)
    with Session(db_engine) as loser, Session(db_engine) as winner:
        real_commit = loser.commit

        def racing_commit():
            ProfileOnboardingService(winner).save(owner, progress(skipped_optional_sections=["credit"]))
            real_commit()

        monkeypatch.setattr(loser, "commit", racing_commit)
        with pytest.raises(HTTPException) as conflict:
            ProfileOnboardingService(loser).save(owner, progress(completed_optional_sections=["goals"]))
        assert conflict.value.status_code == 409
        assert conflict.value.detail["current_revision"] == 1
        assert ProfileOnboardingService(winner).get(owner)["skipped_optional_sections"] == ["credit"]


def test_onboarding_draft_is_exact_json_and_has_owner_scoped_export_and_purge(db_engine):
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        first, second = synthetic_user(db, 1), synthetic_user(db, 2)
        ProfileOnboardingService(db).save(first, progress(draft_essentials={
            "monthly_income": "1,18,24,657.23", "monthly_expenses": " ",
            "existing_debts": "0", "monthly_reserve_funding": "0.01"}))
        ProfileOnboardingService(db).save(second, progress(draft_essentials={"monthly_income": "1"}))
    with Session(db_engine) as db:
        draft = ProfileOnboardingService(db).get(first)["draft_essentials"]
        assert draft["monthly_income"] == "11824657.23"
        assert draft["monthly_expenses"] is None
        assert draft["existing_debts"] == "0.00"
        assert draft["monthly_reserve_funding"] == "0.01"
        raw = db.execute(text("SELECT progress FROM profile_onboarding_progress WHERE user_id=:owner"),
                         {"owner": first}).scalar_one()
        import json
        assert json.loads(raw)["draft_essentials"] == draft
        store = _registry["profile_onboarding"]
        exported = store.export(db, first)["profile_onboarding_progress"]
        assert len(exported) == 1 and exported[0]["progress"]["draft_essentials"] == draft
        store.purge(db, first)
        store.purge(db, first)
        db.commit()
        assert db.get(ProfileOnboardingProgress, first) is None
        assert ProfileOnboardingService(db).get(second)["draft_essentials"]["monthly_income"] == "1.00"


def test_onboarding_legacy_markers_read_as_empty_draft_without_rewrite(db_engine):
    from datetime import datetime
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        owner = synthetic_user(db, 1)
        markers = {"completed_essential_steps": ["monthly_money"],
                   "completed_optional_sections": [], "skipped_optional_sections": []}
        db.add(ProfileOnboardingProgress(user_id=owner, schema_version=1, revision=4,
                                        progress=markers, updated_at=datetime(2026, 11, 9)))
        db.commit()
        read = ProfileOnboardingService(db).get(owner)
        assert read["revision"] == 4
        assert all(value is None for value in read["draft_essentials"].values())
        same = ProfileOnboardingService(db).save(owner, progress(4, **markers))
        assert same == read
        assert db.get(ProfileOnboardingProgress, owner).progress == markers


def test_onboarding_draft_stale_identical_write_is_rejected(db_engine):
    from fastapi import HTTPException
    from sqlalchemy.orm import Session
    with Session(db_engine) as setup:
        owner = synthetic_user(setup, 1)
        ProfileOnboardingService(setup).save(owner, progress(draft_essentials={"monthly_income": "1"}))
    with Session(db_engine, expire_on_commit=False) as older, Session(db_engine) as newer:
        stale_row = older.get(ProfileOnboardingProgress, owner)
        older.commit()
        ProfileOnboardingService(newer).save(owner, progress(1, draft_essentials={"monthly_income": "2"}))
        assert stale_row.revision == 1
        with pytest.raises(HTTPException) as conflict:
            ProfileOnboardingService(older).save(owner, progress(1, draft_essentials={"monthly_income": "1"}))
        assert conflict.value.status_code == 409
        assert conflict.value.detail["current_revision"] == 2
        assert ProfileOnboardingService(newer).get(owner)["draft_essentials"]["monthly_income"] == "2.00"


def test_onboarding_credit_and_goals_have_exact_owner_scoped_export_and_purge(db_engine):
    import json
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        first, second = synthetic_user(db, 1), synthetic_user(db, 2)
        ProfileOnboardingService(db).save(first, progress(draft_essentials={
            "credit_score": 740, "monthly_credit_spend": "1,18,24,657.23",
            "financial_goals": ["house", "retirement"]}))
        ProfileOnboardingService(db).save(second, progress(draft_essentials={
            "credit_score": " ", "monthly_credit_spend": None, "financial_goals": None}))
    with Session(db_engine) as db:
        draft = ProfileOnboardingService(db).get(first)["draft_essentials"]
        assert draft["credit_score"] == 740
        assert draft["monthly_credit_spend"] == "11824657.23"
        assert draft["financial_goals"] == ["house", "retirement"]
        raw = db.execute(text("SELECT progress FROM profile_onboarding_progress WHERE user_id=:owner"),
                         {"owner": first}).scalar_one()
        assert json.loads(raw)["draft_essentials"] == draft
        store = _registry["profile_onboarding"]
        exported = store.export(db, first)["profile_onboarding_progress"]
        assert len(exported) == 1 and exported[0]["user_id"] == first
        assert exported[0]["progress"]["draft_essentials"] == draft
        other = store.export(db, second)["profile_onboarding_progress"]
        assert len(other) == 1 and other[0]["user_id"] == second
        for field in ("credit_score", "monthly_credit_spend", "financial_goals"):
            assert other[0]["progress"]["draft_essentials"][field] is None
        store.purge(db, first)
        store.purge(db, first)
        db.commit()
        assert db.get(ProfileOnboardingProgress, first) is None
        assert store.export(db, first)["profile_onboarding_progress"] == []
        assert all(value is None for value in ProfileOnboardingService(db).get(first)["draft_essentials"].values())
        assert store.export(db, second)["profile_onboarding_progress"] == other


def test_onboarding_essential_only_legacy_draft_adds_null_credit_and_goals_without_rewrite(db_engine):
    from datetime import datetime
    from sqlalchemy.orm import Session
    with Session(db_engine) as db:
        owner = synthetic_user(db, 1)
        old_progress = {"completed_essential_steps": [], "completed_optional_sections": [],
                        "skipped_optional_sections": [], "draft_essentials": {"monthly_income": "1.00"}}
        db.add(ProfileOnboardingProgress(user_id=owner, schema_version=1, revision=4,
                                        progress=old_progress, updated_at=datetime(2026, 11, 9)))
        db.commit()
        read = ProfileOnboardingService(db).get(owner)
        for field in ("credit_score", "monthly_credit_spend", "financial_goals"):
            assert read["draft_essentials"][field] is None
        assert read["draft_essentials"]["monthly_income"] == "1.00"
        assert read["revision"] == 4
        assert read["updated_at"] == datetime(2026, 11, 9)
        assert ProfileOnboardingService(db).save(owner, progress(4, **old_progress)) == read
        assert db.get(ProfileOnboardingProgress, owner).progress == old_progress


def test_onboarding_credit_and_goals_reject_stale_session_identical_write(db_engine):
    from fastapi import HTTPException
    from sqlalchemy.orm import Session
    old_draft = {"credit_score": 740, "monthly_credit_spend": "1.01", "financial_goals": ["house"]}
    new_draft = {"credit_score": None, "monthly_credit_spend": None, "financial_goals": ["retirement"]}
    with Session(db_engine) as setup:
        owner = synthetic_user(setup, 1)
        ProfileOnboardingService(setup).save(owner, progress(draft_essentials=old_draft))
    with Session(db_engine, expire_on_commit=False) as older, Session(db_engine) as newer:
        stale_row = older.get(ProfileOnboardingProgress, owner)
        older.commit()
        current = ProfileOnboardingService(newer).save(owner, progress(1, draft_essentials=new_draft))
        assert stale_row.revision == 1
        with pytest.raises(HTTPException) as conflict:
            ProfileOnboardingService(older).save(owner, progress(1, draft_essentials=old_draft))
        assert conflict.value.status_code == 409
        assert conflict.value.detail["current_revision"] == 2
        assert ProfileOnboardingService(newer).get(owner) == current
