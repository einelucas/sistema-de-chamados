"""Persist immutable snapshots for transactional ticket emails."""
from alembic import op
import sqlalchemy as sa

revision = "0011_support_mail_payload"
down_revision = "0010_nexotiva_sla_metadata"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("support_outbox", sa.Column("mail_payload", sa.JSON(), nullable=True))


def downgrade():
    raise NotImplementedError("Preserve pending notification snapshots.")
