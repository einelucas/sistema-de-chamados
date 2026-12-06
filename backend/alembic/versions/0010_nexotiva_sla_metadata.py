"""Persist Nexotiva service metadata and configurable SLA holidays/overrides."""
from alembic import op
import sqlalchemy as sa

revision = "0010_nexotiva_sla_metadata"
down_revision = "0009_nexotiva_service_sla"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("nexotiva_tickets", sa.Column("service_code", sa.String(12), nullable=True))
    op.add_column("nexotiva_tickets", sa.Column("operational_impact", sa.String(80), nullable=True))
    op.create_index("ix_nexotiva_tickets_service_code", "nexotiva_tickets", ["service_code"])
    op.add_column("sla_policies", sa.Column("holiday_dates", sa.JSON(), server_default=sa.text("'[]'"), nullable=False))
    op.add_column("requests", sa.Column("sla_resolution_override_minutes", sa.Integer(), nullable=True))
    # Existing tickets remain untouched and use the compatible description parser.


def downgrade():
    raise NotImplementedError("Migration aditiva: preserve os metadados e feriados cadastrados.")
