"""Modelo de solicitacao (chamado interno)."""
from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, text, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import RequestCategory, RequestPriority, RequestStatus


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        Index("ix_requests_status_priority", "status", "priority"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[RequestCategory] = mapped_column(
        Enum(RequestCategory, name="request_category"), nullable=False
    )
    priority: Mapped[RequestPriority] = mapped_column(
        Enum(RequestPriority, name="request_priority"), default=RequestPriority.MEDIA, nullable=False
    )
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, name="request_status"), default=RequestStatus.ABERTA, nullable=False
    )

    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text('1'), nullable=False)
    __mapper_args__ = {'version_id_col': version}

    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True)

    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_response_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    sla_resolution_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    sla_resolution_override_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sla_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_paused_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    sla_policy_id: Mapped[int | None] = mapped_column(ForeignKey("sla_policies.id", ondelete="SET NULL"), nullable=True)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    waiting_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    is_deleted: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    nexotiva = relationship('NexotivaTicket', uselist=False, lazy='selectin')
    requester = relationship("User", back_populates="requests_created", foreign_keys=[requester_id])
    assignee = relationship("User", back_populates="requests_assigned", foreign_keys=[assignee_id])
    team = relationship("Team")
    sla_policy = relationship("SlaPolicy")
    comments = relationship("Comment", back_populates="request", cascade="all, delete-orphan")
    history_entries = relationship(
        "RequestHistory", back_populates="request", cascade="all, delete-orphan",
        order_by="RequestHistory.created_at.desc()",
    )
    attachments = relationship("Attachment", back_populates="request", cascade="all, delete-orphan")

    @property
    def service_code(self) -> str | None:
        from app.services.nexotiva_catalog import service_code
        return (self.nexotiva.service_code or service_code(self.description)) if self.nexotiva else None

    @property
    def service_name(self) -> str | None:
        from app.services.nexotiva_catalog import SERVICES
        return SERVICES.get(self.service_code)

    @property
    def application_name(self) -> str | None:
        from app.services.nexotiva_catalog import application_name
        return application_name(self.description) if self.nexotiva else None

    @property
    def operational_impact(self) -> str | None:
        from app.services.nexotiva_catalog import operational_impact
        return (self.nexotiva.operational_impact or operational_impact(self.description)) if self.nexotiva else None

    @property
    def sla_state(self) -> str:
        from app.services.sla_service import SlaService
        return SlaService.state(self)

    @property
    def sla_response_state(self) -> str:
        from app.services.sla_service import SlaService
        return SlaService.response_state(self)

    @property
    def sla_resolution_state(self) -> str:
        from app.services.sla_service import SlaService
        return SlaService.resolution_state(self)

    @property
    def sla_paused(self) -> bool:
        return self.sla_paused_at is not None
