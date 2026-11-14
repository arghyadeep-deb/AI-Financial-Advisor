"""Owner-scoped progress with its own CAS revision and privacy lifecycle.

The model lives in this owned profile module; Alembic owns schema creation.
Progress is a UI bookmark, never evidence of financial completeness or consent.
"""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, update
from sqlalchemy.exc import IntegrityError

from backend.models.models import Base
from backend.core.owned_stores import register_database_store
from backend.schemas.profile import OnboardingDraftEssentials


class ProfileOnboardingProgress(Base):
    __tablename__ = "profile_onboarding_progress"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    schema_version = Column(Integer, nullable=False)
    revision = Column(Integer, nullable=False)
    progress = Column(JSON, nullable=False)
    updated_at = Column(DateTime, nullable=False)


register_database_store("profile_onboarding", [ProfileOnboardingProgress],
                        "resumable profile UI progress and drafts; not consent or financial evidence")


def _normalized_progress(data):
    # Old schema-v1 records contain only markers. Supply unknown draft fields
    # on read without backfilling or changing the owner's revision/timestamp.
    return {
        **{key: sorted(data.get(key, [])) for key in (
            "completed_essential_steps", "completed_optional_sections", "skipped_optional_sections")},
        "draft_essentials": {**OnboardingDraftEssentials().model_dump(),
                             **data.get("draft_essentials", {})},
    }


class ProfileOnboardingService:
    def __init__(self, db):
        self.db = db

    def get(self, user_id):
        row = self.db.get(ProfileOnboardingProgress, user_id, populate_existing=True)
        if row is None:
            return {"schema_version": 1, "revision": 0, **_normalized_progress({}),
                    "updated_at": None}
        return {"schema_version": row.schema_version, "revision": row.revision,
                **_normalized_progress(row.progress), "updated_at": row.updated_at}

    def _conflict(self, user_id):
        self.db.rollback()
        raise HTTPException(409, detail={
            "code": "onboarding_revision_conflict",
            "message": "Onboarding progress changed. Reload it and retry.",
            "current_revision": self.get(user_id)["revision"],
        })

    def save(self, user_id, payload):
        data = payload.model_dump()
        expected = data.pop("expected_revision")
        version = data.pop("schema_version")
        progress = _normalized_progress(data)
        # Refresh before the no-op check too: a stale identity-map entry must
        # never acknowledge an old draft as though it were the current save.
        row = self.db.get(ProfileOnboardingProgress, user_id, populate_existing=True)
        if expected != (row.revision if row is not None else 0):
            self._conflict(user_id)
        if row is not None and row.schema_version == version and _normalized_progress(row.progress) == progress:
            return self.get(user_id)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if row is None:
            self.db.add(ProfileOnboardingProgress(user_id=user_id, schema_version=version,
                        revision=1, progress=progress, updated_at=now))
            try:
                self.db.commit()
            except IntegrityError:
                # Another first save won the unique owner key.
                self._conflict(user_id)
        else:
            result = self.db.execute(update(ProfileOnboardingProgress).where(
                ProfileOnboardingProgress.user_id == user_id,
                ProfileOnboardingProgress.revision == expected).values(
                    schema_version=version, revision=expected + 1, progress=progress, updated_at=now))
            if result.rowcount != 1:
                self._conflict(user_id)
            self.db.commit()
        self.db.expire_all()
        return self.get(user_id)
