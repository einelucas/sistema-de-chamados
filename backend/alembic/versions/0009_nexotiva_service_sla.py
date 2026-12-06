"""Service-specific SLA policies and unclassified intake."""
from alembic import op
import sqlalchemy as sa

revision = "0009_nexotiva_service_sla"
down_revision = "0008_service_desk_operations"
branch_labels = None
depends_on = None

def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TYPE request_priority ADD VALUE IF NOT EXISTS 'NAO_CLASSIFICADA'")
    op.add_column("sla_policies", sa.Column("service_code", sa.String(12), nullable=True))
    table = sa.table("sla_policies", *[sa.column(x) for x in ["name","service_code","priority","response_minutes","resolution_minutes","business_start_hour","business_end_hour","timezone","weekdays","is_active"]])
    # Existing Central calendar: weekdays 08:00–18:00, Campo Grande.
    rows = [
        ("NX.001",None,120,480),("NX.002",None,120,1200),
        ("NX.003",None,480,7200),("NX.004",None,480,4200),("NX.005",None,240,600),
        ("NX.002","CRITICA",60,240),("NX.002","ALTA",120,480),
        ("NX.002","MEDIA",240,1200),("NX.002","BAIXA",480,3000),
    ]
    op.bulk_insert(table,[dict(name=code+" — "+(priority or "Padrão"),service_code=code,priority=priority,response_minutes=response,resolution_minutes=resolution,business_start_hour=8,business_end_hour=18,timezone="America/Campo_Grande",weekdays="0,1,2,3,4",is_active=True) for code,priority,response,resolution in rows])

def downgrade():
    op.execute("DELETE FROM sla_policies WHERE service_code IS NOT NULL")
    op.drop_column("sla_policies","service_code")
    op.execute("UPDATE requests SET priority = 'MEDIA' WHERE priority = 'NAO_CLASSIFICADA'")
    # PostgreSQL enum label is intentionally retained for safe rollback.
