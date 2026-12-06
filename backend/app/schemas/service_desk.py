from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class TeamInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    member_ids: list[int] = Field(default_factory=list)
    is_active: bool = True


class TeamOut(BaseModel):
    id: int
    name: str
    description: str | None
    is_active: bool
    member_ids: list[int]


class SlaPolicyInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    service_code: str | None = Field(default=None, pattern=r'^NX\.00[1-5]
    category: str | None = None
    company_id: str | None = Field(default=None, max_length=36)
    response_minutes: int = Field(ge=1, le=525600)
    resolution_minutes: int = Field(ge=1, le=525600)
    business_start_hour: int = Field(default=8, ge=0, le=23)
    business_end_hour: int = Field(default=18, ge=1, le=24)
    timezone: str = Field(default="America/Campo_Grande", min_length=1, max_length=64)
    weekdays: str = Field(default="0,1,2,3,4", pattern=r"^[0-6](,[0-6])*$")
    is_active: bool = True

    @model_validator(mode="after")
    def valid_window(self):
        if self.business_end_hour <= self.business_start_hour:
            raise ValueError("O fim do expediente deve ser posterior ao início")
        if self.resolution_minutes < self.response_minutes:
            raise ValueError("O prazo de resolução não pode ser menor que o de resposta")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Informe um fuso horário IANA válido") from exc
        return self


class SlaPolicyOut(SlaPolicyInput):
    model_config = ConfigDict(from_attributes=True)
    id: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    request_id: int | None
    title: str
    message: str
    kind: str
    read_at: datetime | None
    created_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str | None
    details: str | None
    created_at: datetime
)
    priority: str | None = None
    category: str | None = None
    company_id: str | None = Field(default=None, max_length=36)
    response_minutes: int = Field(ge=1, le=525600)
    resolution_minutes: int = Field(ge=1, le=525600)
    business_start_hour: int = Field(default=8, ge=0, le=23)
    business_end_hour: int = Field(default=18, ge=1, le=24)
    timezone: str = Field(default="America/Campo_Grande", min_length=1, max_length=64)
    weekdays: str = Field(default="0,1,2,3,4", pattern=r"^[0-6](,[0-6])*$")
    is_active: bool = True

    @model_validator(mode="after")
    def valid_window(self):
        if self.business_end_hour <= self.business_start_hour:
            raise ValueError("O fim do expediente deve ser posterior ao início")
        if self.resolution_minutes < self.response_minutes:
            raise ValueError("O prazo de resolução não pode ser menor que o de resposta")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Informe um fuso horário IANA válido") from exc
        return self


class SlaPolicyOut(SlaPolicyInput):
    model_config = ConfigDict(from_attributes=True)
    id: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    request_id: int | None
    title: str
    message: str
    kind: str
    read_at: datetime | None
    created_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str | None
    details: str | None
    created_at: datetime
