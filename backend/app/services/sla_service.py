"""SLA policy selection and business-hour deadline calculations."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.nexotiva_ticket import NexotivaTicket
from app.models.request import Request
from app.models.service_desk import SlaPolicy
from app.services.nexotiva_catalog import service_code


def add_business_minutes(start: datetime, minutes: float, policy: SlaPolicy) -> datetime:
    """Add minutes inside the policy's local work window and return a UTC deadline."""
    local_timezone = ZoneInfo(policy.timezone or "America/Campo_Grande")
    current = as_utc(start).astimezone(local_timezone)
    remaining = max(0, minutes * 60)
    weekdays = {int(day) for day in policy.weekdays.split(",") if day.strip().isdigit()}
    if not weekdays or not 0 <= policy.business_start_hour < policy.business_end_hour <= 24:
        raise ValueError("Calendário de SLA inválido")
    holidays = set(policy.holiday_dates or [])
    while remaining:
        if current.date().isoformat() in holidays or current.weekday() not in weekdays or (policy.business_end_hour < 24 and current.hour >= policy.business_end_hour):
            current = (current + timedelta(days=1)).replace(hour=policy.business_start_hour, minute=0, second=0, microsecond=0)
            continue
        if current.hour < policy.business_start_hour:
            current = current.replace(hour=policy.business_start_hour, minute=0, second=0, microsecond=0)
        end = (current + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0) if policy.business_end_hour == 24 else current.replace(hour=policy.business_end_hour, minute=0, second=0, microsecond=0)
        available = max(0, (end - current).total_seconds())
        if available == 0:
            current = (current + timedelta(days=1)).replace(hour=policy.business_start_hour, minute=0, second=0, microsecond=0)
            continue
        step = min(remaining, available)
        current += timedelta(seconds=step)
        remaining -= step
    return current.astimezone(timezone.utc)


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def business_seconds_between(start: datetime, end: datetime, policy: SlaPolicy) -> int:
    zone = ZoneInfo(policy.timezone or "America/Campo_Grande")
    start, end = as_utc(start).astimezone(zone), as_utc(end).astimezone(zone)
    weekdays = {int(day) for day in policy.weekdays.split(",") if day.strip().isdigit()}
    day = start.replace(hour=0, minute=0, second=0, microsecond=0)
    total = 0.0
    holidays = set(policy.holiday_dates or [])
    while day < end:
        if day.weekday() in weekdays and day.date().isoformat() not in holidays:
            opening = day + timedelta(hours=policy.business_start_hour)
            closing = day + timedelta(hours=policy.business_end_hour)
            total += max(0, (min(end, closing) - max(start, opening)).total_seconds())
        day += timedelta(days=1)
    return int(total)


class SlaService:
    def __init__(self, db: Session):
        self.db = db

    def select_policy(self, request: Request) -> SlaPolicy | None:
        link = self.db.get(NexotivaTicket, request.id)
        company_id = link.company_id if link else None
        policies = list(self.db.scalars(select(SlaPolicy).where(SlaPolicy.is_active.is_(True))))
        code = (link.service_code or service_code(request.description)) if link else None
        matches = [p for p in policies if (p.service_code is None or p.service_code == code) and (p.priority is None or ((not code or code == "NX.002") and p.priority == request.priority.value)) and (p.category is None or p.category == request.category.value) and (p.company_id is None or p.company_id == company_id)]
        matches.sort(key=lambda p: (p.service_code is not None, p.priority is not None, p.company_id is not None, p.category is not None, -p.id), reverse=True)
        return matches[0] if matches else None

    def apply(self, request: Request, now: datetime | None = None) -> None:
        policy = self.select_policy(request)
        if not policy:
            return
        start = request.created_at or now or datetime.now(timezone.utc)
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        request.sla_policy_id = policy.id
        if request.first_response_at is None or request.sla_response_due_at is None:
            request.sla_response_due_at = add_business_minutes(start, policy.response_minutes, policy)
        resolution_minutes = request.sla_resolution_override_minutes or policy.resolution_minutes
        request.sla_resolution_due_at = add_business_minutes(start, resolution_minutes + (request.sla_paused_seconds or 0) / 60, policy)

    @staticmethod
    def state(request: Request, now: datetime | None = None) -> str:
        def utc(value: datetime | None) -> datetime | None:
            if value is None:
                return None
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

        now = utc(now) or datetime.now(timezone.utc)
        due = utc(request.sla_resolution_due_at)
        completed_at = utc(request.completed_at)
        if request.status.value == "CANCELADA":
            return "NO_POLICY"
        if request.status.value == "CONCLUIDA":
            response_due = utc(request.sla_response_due_at)
            first_response = utc(request.first_response_at)
            if response_due and (not first_response or first_response > response_due):
                return "BREACHED"
            return "MET" if not due or (completed_at and completed_at <= due) else "BREACHED"
        if not due:
            return "NO_POLICY"
        response_due = utc(request.sla_response_due_at)
        first_response = utc(request.first_response_at)
        if response_due and (first_response or now) > response_due:
            return "BREACHED"
        if request.sla_paused_at is not None:
            now = utc(request.sla_paused_at) or now
        if due <= now:
            return "BREACHED"
        created_at = utc(request.created_at) or now
        total = max(1, (due - created_at).total_seconds())
        remaining = (due - now).total_seconds()
        return "AT_RISK" if remaining / total <= .2 else "ON_TRACK"

    def pause(self, request: Request, now: datetime) -> None:
        if request.sla_paused_at is None:
            request.sla_paused_at = now

    def resume(self, request: Request, now: datetime) -> None:
        if request.sla_paused_at is None:
            return
        policy = self.db.get(SlaPolicy, request.sla_policy_id) if request.sla_policy_id else None
        if policy:
            seconds = business_seconds_between(request.sla_paused_at, now, policy)
            request.sla_paused_seconds = (request.sla_paused_seconds or 0) + seconds
            if request.sla_resolution_due_at and seconds:
                request.sla_resolution_due_at = add_business_minutes(request.sla_resolution_due_at, seconds / 60, policy)
        request.sla_paused_at = None
