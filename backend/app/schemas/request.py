"""Schemas de entrada e saida relacionados a solicitacoes."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RequestCategory, RequestPriority, RequestStatus
from app.schemas.user import UserOut


class RequestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3)
    category: RequestCategory
    priority: RequestPriority = RequestPriority.MEDIA
    due_date: datetime | None = None


class NexotivaMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    company_id: str
    company_name: str
    user_name: str
    user_email: str
    module_slug: str
    module_name: str

class RequestUpdate(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=3)
    category: RequestCategory | None = None
    due_date: datetime | None = None


class RequestStatusUpdate(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)
    status: RequestStatus
    waiting_for_customer: bool = False
    reason: str | None = Field(default=None, max_length=500)


class RequestPriorityUpdate(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)
    priority: RequestPriority


class RequestSlaResolutionUpdate(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)
    resolution_minutes: int = Field(ge=1, le=525600)
    reason: str = Field(min_length=3, max_length=350)


class RequestAssigneeUpdate(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)
    assignee_id: int | None = None


class RequestTeamUpdate(BaseModel):
    expected_version: int | None = Field(default=None, ge=1)
    team_id: int | None = None


class TeamSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    nexotiva: NexotivaMetadata | None = None
    service_code: str | None = None
    service_name: str | None = None
    operational_impact: str | None = None
    application_name: str | None = None
    title: str
    description: str
    category: RequestCategory
    priority: RequestPriority
    status: RequestStatus
    requester: UserOut
    assignee: UserOut | None
    team: TeamSummary | None = None
    due_date: datetime | None
    completed_at: datetime | None
    first_response_at: datetime | None = None
    first_resolved_at: datetime | None = None
    sla_response_due_at: datetime | None = None
    sla_resolution_due_at: datetime | None = None
    sla_state: str = "NO_POLICY"
    sla_response_state: str = "NO_POLICY"
    sla_resolution_state: str = "NO_POLICY"
    sla_paused: bool = False
    sla_resolution_override_minutes: int | None = None
    reopened_count: int = 0
    waiting_reason: str | None = None
    cancellation_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class RequestListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    nexotiva: NexotivaMetadata | None = None
    service_code: str | None = None
    service_name: str | None = None
    operational_impact: str | None = None
    application_name: str | None = None
    title: str
    category: RequestCategory
    priority: RequestPriority
    status: RequestStatus
    requester: UserOut
    assignee: UserOut | None
    team: TeamSummary | None = None
    due_date: datetime | None
    sla_response_due_at: datetime | None = None
    sla_resolution_due_at: datetime | None = None
    sla_state: str = "NO_POLICY"
    created_at: datetime
    updated_at: datetime
