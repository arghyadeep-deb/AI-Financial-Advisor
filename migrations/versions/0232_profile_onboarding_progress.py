"""Independent, owner-scoped onboarding progress; no inferred legacy completion.

Existing profiles and money are untouched. Roll forward to recover; a downgrade
with saved progress is refused so no user record is silently removed.
"""
from alembic import op
import sqlalchemy as sa


revision = "0232"
down_revision = "0231"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "profile_onboarding_progress",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("progress", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM profile_onboarding_progress")).scalar_one():
        raise RuntimeError("Saved onboarding progress exists; preserve it and use forward recovery")
    op.drop_table("profile_onboarding_progress")
