"""Regras de negocio de comentarios em solicitacoes."""
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.comment import Comment
from app.models.enums import HistoryAction, UserRole
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.request_repository import RequestRepository
from app.schemas.comment import CommentCreate, CommentUpdate
from app.services.history_service import HistoryService
from app.models.service_desk import Notification
from app.services.support_mail import enqueue


class CommentService:
    def __init__(self, db: Session) -> None:
        self.repo = CommentRepository(db)
        self.requests = RequestRepository(db)
        self.history = HistoryService(db)

    def _ensure_request_exists(self, request_id: int) -> None:
        if not self.requests.get_by_id(request_id):
            raise NotFoundError("Solicitacao nao encontrada")

    def list_comments(self, request_id: int) -> list[Comment]:
        self._ensure_request_exists(request_id)
        return self.repo.list_by_request(request_id)

    def create_comment(self, request_id: int, payload: CommentCreate, user: User) -> Comment:
        self._ensure_request_exists(request_id)
        comment = Comment(content=payload.content, author_id=user.id, request_id=request_id, public_reply=payload.public_reply)
        comment = self.repo.create(comment)
        request = self.requests.get_by_id(request_id)
        if request and payload.public_reply and user.role in (UserRole.ADMIN, UserRole.ANALYST) and request.first_response_at is None:
            request.first_response_at = datetime.now(timezone.utc)
        if request:
            targets = {uid for uid in (request.requester_id, request.assignee_id) if uid and uid != user.id}
            for uid in targets:
                self.repo.db.add(Notification(user_id=uid, request_id=request_id, title=f"Nova interação no chamado #{request_id}", message=payload.content[:180], kind="COMMENT"))
        if request and payload.public_reply and user.role in (UserRole.ADMIN, UserRole.ANALYST):
            enqueue(self.repo.db, request, "support_reply")
        self.history.log(request_id, user.id, HistoryAction.COMENTARIO_ADICIONADO)
        return comment

    def _get_owned_comment(self, comment_id: int, user: User) -> Comment:
        comment = self.repo.get_by_id(comment_id)
        if not comment:
            raise NotFoundError("Comentario nao encontrado")
        request = self.requests.get_by_id(comment.request_id)
        if not request or (user.role == UserRole.USER and user.id not in (request.requester_id, request.assignee_id)):
            raise ForbiddenError('Sem acesso ao chamado')
        if comment.author.integration_identity:
            raise ForbiddenError('Respostas do cliente não podem ser alteradas pelo atendimento')
        if comment.author_id != user.id and user.role != UserRole.ADMIN:
            raise ForbiddenError("Voce so pode alterar seus proprios comentarios")
        return comment

    def update_comment(self, comment_id: int, payload: CommentUpdate, user: User) -> Comment:
        comment = self._get_owned_comment(comment_id, user)
        comment.content = payload.content
        return self.repo.update(comment)

    def delete_comment(self, comment_id: int, user: User) -> None:
        comment = self._get_owned_comment(comment_id, user)
        self.repo.delete(comment)
