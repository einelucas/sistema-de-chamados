"""Service desk operations: teams, SLA, notifications, audit and reset requests."""
from alembic import op
import sqlalchemy as sa

revision = "0008_service_desk_operations"
down_revision = "0007_first_access"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("support_outbox", sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("support_outbox", sa.Column("next_attempt_at", sa.DateTime(timezone=True)))
    op.add_column("support_outbox", sa.Column("last_error", sa.String(500)))
    op.add_column("support_outbox", sa.Column("dead_lettered_at", sa.DateTime(timezone=True)))
    op.create_table("teams", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("name", sa.String(120), nullable=False, unique=True), sa.Column("description", sa.String(500)), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_table("team_members", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="CASCADE"), nullable=False), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.UniqueConstraint("team_id", "user_id", name="uq_team_member"))
    op.create_index("ix_team_members_team_id", "team_members", ["team_id"])
    op.create_index("ix_team_members_user_id", "team_members", ["user_id"])
    op.create_table("sla_policies", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("name", sa.String(120), nullable=False, unique=True), sa.Column("priority", sa.String(20)), sa.Column("category", sa.String(30)), sa.Column("company_id", sa.String(36)), sa.Column("response_minutes", sa.Integer(), nullable=False), sa.Column("resolution_minutes", sa.Integer(), nullable=False), sa.Column("business_start_hour", sa.Integer(), nullable=False, server_default="8"), sa.Column("business_end_hour", sa.Integer(), nullable=False, server_default="18"), sa.Column("timezone", sa.String(64), nullable=False, server_default="America/Campo_Grande"), sa.Column("weekdays", sa.String(20), nullable=False, server_default="0,1,2,3,4"), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    for col in ("priority", "category", "company_id"):
        op.create_index(f"ix_sla_policies_{col}", "sla_policies", [col])
    op.bulk_insert(sa.table("sla_policies", sa.column("name", sa.String), sa.column("priority", sa.String), sa.column("response_minutes", sa.Integer), sa.column("resolution_minutes", sa.Integer), sa.column("business_start_hour", sa.Integer), sa.column("business_end_hour", sa.Integer), sa.column("timezone", sa.String), sa.column("weekdays", sa.String), sa.column("is_active", sa.Boolean)), [
        {"name": "Baixa prioridade", "priority": "BAIXA", "response_minutes": 480, "resolution_minutes": 2400, "business_start_hour": 8, "business_end_hour": 18, "weekdays": "0,1,2,3,4", "is_active": True},
        {"name": "Média prioridade", "priority": "MEDIA", "response_minutes": 240, "resolution_minutes": 1440, "business_start_hour": 8, "business_end_hour": 18, "weekdays": "0,1,2,3,4", "is_active": True},
        {"name": "Alta prioridade", "priority": "ALTA", "response_minutes": 60, "resolution_minutes": 480, "business_start_hour": 8, "business_end_hour": 18, "weekdays": "0,1,2,3,4", "is_active": True},
        {"name": "Crítica", "priority": "CRITICA", "response_minutes": 30, "resolution_minutes": 240, "business_start_hour": 8, "business_end_hour": 18, "weekdays": "0,1,2,3,4", "is_active": True},
    ])
    op.add_column("requests", sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="SET NULL")))
    op.add_column("requests", sa.Column("first_response_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("first_resolved_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("sla_response_due_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("sla_resolution_due_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("sla_paused_at", sa.DateTime(timezone=True)))
    op.add_column("requests", sa.Column("sla_paused_seconds", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("requests", sa.Column("sla_policy_id", sa.Integer(), sa.ForeignKey("sla_policies.id", ondelete="SET NULL")))
    op.add_column("requests", sa.Column("reopened_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("requests", sa.Column("waiting_reason", sa.String(200)))
    op.add_column("requests", sa.Column("cancellation_reason", sa.String(500)))
    for col in ("team_id", "sla_response_due_at", "sla_resolution_due_at"):
        op.create_index(f"ix_requests_{col}", "requests", [col])
    op.create_table("notifications", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("request_id", sa.Integer(), sa.ForeignKey("requests.id", ondelete="CASCADE")), sa.Column("title", sa.String(180), nullable=False), sa.Column("message", sa.String(500), nullable=False), sa.Column("kind", sa.String(30), nullable=False, server_default="INFO"), sa.Column("read_at", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_request_id", "notifications", ["request_id"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])
    op.create_table("audit_logs", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("action", sa.String(80), nullable=False), sa.Column("entity_type", sa.String(50), nullable=False), sa.Column("entity_id", sa.String(80)), sa.Column("details", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_table("password_reset_requests", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("resolved_at", sa.DateTime(timezone=True)))
    op.create_index("ix_password_reset_requests_user_id", "password_reset_requests", ["user_id"])
    op.create_index("ix_password_reset_requests_status", "password_reset_requests", ["status"])


def downgrade():
    op.drop_table("password_reset_requests")
    op.drop_table("audit_logs")
    op.drop_table("notifications")
    for col in ("sla_resolution_due_at", "sla_response_due_at", "team_id"):
        op.drop_index(f"ix_requests_{col}", table_name="requests")
    for col in ("cancellation_reason", "waiting_reason", "reopened_count", "sla_policy_id", "sla_paused_seconds", "sla_paused_at", "sla_resolution_due_at", "sla_response_due_at", "first_resolved_at", "first_response_at", "team_id"):
        op.drop_column("requests", col)
    op.drop_table("sla_policies")
    op.drop_table("team_members")
    op.drop_table("teams")
    for col in ("dead_lettered_at", "last_error", "next_attempt_at", "attempt_count"):
        op.drop_column("support_outbox", col)
