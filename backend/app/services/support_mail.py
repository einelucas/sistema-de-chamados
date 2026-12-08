"""Transactional mail snapshots for Nexotiva; enqueue in the ticket transaction."""
from datetime import datetime, timezone
from uuid import uuid4

from app.core.config import settings
from app.models.nexotiva_ticket import NexotivaTicket
from app.models.support_sync import SupportOutbox
from app.services.sla_service import as_utc


def iso(value):
    return as_utc(value).isoformat() if value else None


def enqueue(db, request, kind, detail="", previous_due=None):
    link = db.get(NexotivaTicket, request.id)
    if not link:
        return
    payload = {
        "event": kind, "title": request.title, "status": request.status.value,
        "service": " — ".join(x for x in (request.service_code, request.service_name) if x) or link.module_name,
        "detail": detail[:500], "opened_at": iso(request.created_at),
        "completed_at": iso(request.completed_at), "due_at": iso(request.sla_resolution_due_at),
        "previous_due_at": iso(previous_due),
    }
    db.add(SupportOutbox(id=str(uuid4()), company_id=link.company_id, user_id=link.user_id,
                         ticket_id=request.id, kind="mail", mail_payload=payload,
                         created_at=datetime.now(timezone.utc)))

def enqueue_opening(db, request, link):
    # Both the ticket and its opening event are committed by create_ticket.
    payload = {
        "title": request.title, "company_name": link.company_name, "module_name": link.module_name,
        "service_code": request.service_code or "", "service_name": request.service_name or "",
        "created_at": iso(request.created_at), "sla_response_due_at": iso(request.sla_response_due_at),
    }
    db.add(SupportOutbox(id=str(uuid4()), company_id=link.company_id, user_id=link.user_id,
                         ticket_id=request.id, kind="opening", mail_payload=payload,
                         created_at=datetime.now(timezone.utc)))
