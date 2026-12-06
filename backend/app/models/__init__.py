"""Agrega todos os modelos para que o Alembic e o SQLAlchemy os enxerguem."""
from app.models.attachment import Attachment
from app.models.comment import Comment
from app.models.history import RequestHistory
from app.models.request import Request
from app.models.user import User

from app.models.nexotiva_ticket import NexotivaTicket

from app.models.support_sync import SupportRevision, SupportOutbox
from app.models.service_desk import Team, TeamMember, SlaPolicy, Notification, AuditLog, PasswordResetRequest

__all__ = ["User", "Request", "Comment", "RequestHistory", "Attachment", "NexotivaTicket", "Team", "TeamMember", "SlaPolicy", "Notification", "AuditLog", "PasswordResetRequest"]
