"""Optional manual credit evidence; legacy observations remain unverified."""
from alembic import op
import sqlalchemy as sa

revision = '0260'
down_revision = '0232'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('manual_credit_entries', sa.Column('details', sa.JSON(), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text(
            'SELECT COUNT(*) FROM manual_credit_entries WHERE details IS NOT NULL')).scalar_one():
        raise RuntimeError('Manual credit evidence exists; export it and use forward recovery')
    op.drop_column('manual_credit_entries', 'details')
