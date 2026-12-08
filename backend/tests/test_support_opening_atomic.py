from uuid import uuid4
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from app.database.base import Base
from app.models import User, Request, NexotivaTicket
from app.models.enums import RequestCategory
from app.models.support_sync import SupportOutbox
from app.services import support_sync  # register the same production flush listener
from app.services.support_mail import enqueue_opening


def test_opening_event_commits_or_rolls_back_with_ticket():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        customer = User(name="Cliente",email="test@example.com",hashed_password="not-used")
        db.add(customer)
        db.commit()
        def stage():
            ticket = Request(title="Teste", description="Serviço: NX.004 — Solicitar melhoria",
                             category=RequestCategory.OUTROS, requester_id=customer.id)
            db.add(ticket)
            db.flush()
            link = NexotivaTicket(request_id=ticket.id, company_id=str(uuid4()), company_name="Empresa",
                user_id=str(uuid4()), user_name="Cliente", user_email="test@example.com",
                module_slug="geral", module_name="Geral", client_request_id=str(uuid4()), service_code="NX.004")
            db.add(link)
            db.flush()
            enqueue_opening(db,ticket,link)
            return ticket.id
        stage()
        db.rollback()
        assert db.scalar(select(func.count()).select_from(Request)) == 0
        assert db.scalar(select(func.count()).select_from(SupportOutbox)) == 0
        ticket_id=stage()
        db.commit()
        event=db.scalar(select(SupportOutbox).where(SupportOutbox.kind=="opening"))
        assert event.ticket_id==ticket_id
        assert event.mail_payload["service_code"]=="NX.004"
        assert event.mail_payload["company_name"]=="Empresa"
        assert db.get(Request,ticket_id) is not None
