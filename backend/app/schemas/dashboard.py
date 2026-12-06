"""Schemas de saida do dashboard consolidado."""
from datetime import datetime

from pydantic import BaseModel

from app.schemas.request import RequestListItem


class CountByLabel(BaseModel):
    label: str
    total: int


class PeriodCount(BaseModel):
    period: str
    total: int


class DashboardSummary(BaseModel):
    total_requests: int
    open_requests: int
    in_progress_requests: int
    completed_requests: int
    overdue_requests: int
    unassigned_requests: int
    sla_at_risk: int
    sla_breached: int
    sla_compliance_percent: float | None
    sla_first_response_compliance_percent: float | None = None
    average_first_response_hours: float | None
    reopened_requests: int
    by_priority: list[CountByLabel]
    by_status: list[CountByLabel]
    by_category: list[CountByLabel]
    created_by_period: list[PeriodCount]
    average_completion_hours: float | None
    recent_requests: list[RequestListItem]
    generated_at: datetime
