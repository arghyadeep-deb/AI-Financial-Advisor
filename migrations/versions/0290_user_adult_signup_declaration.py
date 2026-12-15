"""Signup adult self-declaration on users (unverified; existing users stay NULL)."""
import sqlalchemy as sa
from alembic import op

revision = '0290'
down_revision = '0260'
branch_labels = None
depends_on = None

COLUMNS = (('adult_declared_at', sa.DateTime()), ('adult_statement_version', sa.String(40)),
           ('adult_assurance', sa.String(30)))


def _existing():
    return {c['name'] for c in sa.inspect(op.get_bind()).get_columns('users')}


def upgrade():
    present = _existing()
    for name, kind in COLUMNS:
        if name not in present:   # idempotent: a downgrade keeps the columns
            op.add_column('users', sa.Column(name, kind, nullable=True))


def downgrade():
    # Deliberately keeps the three nullable columns and their data: dropping them would silently destroy
    # recorded declarations, and older code ignores them. Nothing is backfilled in either direction.
    pass
