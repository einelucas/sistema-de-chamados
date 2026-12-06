"""SLA policy selection and business-hour deadline calculations."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.nexotiva_ticket import NexotivaTicket
from app.models.request import Request
from app.models.service_desk import SlaPolicy


def add_business_minutes(start: datetime, minutes: int, policy: SlaPolicy) -> datetime:
    """Add minutes inside the policy's local work window and return a UTC deadline."""
    local_timezone = ZoneInfo(policy.timezone or "America/Campo_Grande")
    current = start.astimezone(local_timezone).replace(second=0, microsecond=0)
    remaining = max(0, minutes)
    weekdays = {int(day) for day in policy.weekdays.split(",") if day.strip().isdigit()}
    while remaining:
        if current.weekday() not in weekdays or (policy.business_end_hour < 24 and current.hour >= policy.business_end_hour):
            current = (current + timedelta(days=1)).replace(hour=policy.business_start_hour, minute=0)
            continue
        if current.hour < policy.business_start_hour:
            current = current.replace(hour=policy.business_start_hour, minute=0)
        end = (current + timedelta(days=1)).replace(hour=0, minute=0) if policy.business_end_hour == 24 else current.replace(hour=policy.business_end_hour, minute=0)
        available = max(0, int((end - current).total_seconds() // 60))
        if available == 0:
            current = (current + timedelta(days=1)).replace(hour=policy.business_start_hour, minute=0)
            continue
        step = min(remaining, available)
        current += timedelta(minutes=step)
        remaining -= step
    return current.astimezone(timezone.utc)


class SlaService:
    def __init__(self, db: Session):
        self.db = db

    def select_policy(self, request: Request) -> SlaPolicy | None:
        link = self.db.get(NexotivaTicket, request.id)
        company_id = link.company_id if link else None
        policies = list(self.db.scalars(select(SlaPolicy).where(SlaPolicy.is_active.is_(True))))
        code = request.description.split(" — ", 1)[0].removeprefix("Serviço: ") if link and request.description.startswith("Serviço: NX.") else None
        matches = [p for p in policies if (p.service_code is None or p.service_code == code) and (p.priority is None or p.priority == request.priority.value) and (p.category is None or p.category == request.category.value) and (p.company_id is None or p.company_id == company_id)]
        matches.sort(key=lambda p: (p.service_code is not None, sum(value is not None for value in (p.company_id, p.category, p.priority))), reverse=True)
        return matches[0] if matches else None

    def apply(self, request: Request, now: datetime | None = None) -> None:
        policy = self.select_policy(request)
        if not policy:
            return
        start = now or request.created_at or datetime.now(timezone.utc)
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        request.sla_policy_id = policy.id
        request.sla_response_due_at = add_business_minutes(start, policy.response_minutes, policy)
        request.sla_resolution_due_at = add_business_minutes(start, policy.resolution_minutes, policy)

    @staticmethod
    def state(request: Request, now: datetime | None = None) -> str:
        def utc(value: datetime | None) -> datetime | None:
            if value is None:
                return None
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

        now = utc(now) or datetime.now(timezone.utc)
        due = utc(request.sla_resolution_due_at)
        completed_at = utc(request.completed_at)
        if request.status.value in ("CONCLUIDA", "CANCELADA"):
            return "MET" if not due or (completed_at and completed_at <= due) else "BREACHED"
        if not due:
            return "NO_POLICY"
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
        paused_at = request.sla_paused_at
        if now.tzinfo is not None and paused_at.tzinfo is None:
            paused_at = paused_at.replace(tzinfo=timezone.utc)
        elif now.tzinfo is None and paused_at.tzinfo is not None:
            now = now.replace(tzinfo=timezone.utc)
        seconds = max(0, int((now - paused_at).total_seconds()))
        request.sla_paused_seconds += seconds
        delay = timedelta(seconds=seconds)
        if request.sla_response_due_at and not request.first_response_at:
            request.sla_response_due_at += delay
        if request.sla_resolution_due_at:
            request.sla_resolution_due_at += delay
        request.sla_paused_at = None
