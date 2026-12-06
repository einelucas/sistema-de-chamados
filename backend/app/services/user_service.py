"""Regras de negocio de usuarios (area administrativa).

Alem do CRUD basico, este servico centraliza duas protecoes de seguranca importantes:
- Nenhuma acao pode remover, desativar ou rebaixar o ULTIMO administrador ativo do sistema,
  o que deixaria o sistema sem ninguem capaz de gerenciar usuarios.
- Um administrador nao pode remover ou desativar a propria conta (autoexclusao), evitando
  bloqueios acidentais de acesso.
"""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.core.integration import reject_integration_user
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import ThemePreferenceUpdate, UserCreate, UserPasswordReset, UserUpdate
from app.models.service_desk import AuditLog, PasswordResetRequest
from datetime import datetime, timezone
from sqlalchemy import select


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def list_users(self, page: int, page_size: int) -> tuple[list[User], int]:
        skip = (page - 1) * page_size
        return self.repo.list_all(skip=skip, limit=page_size)

    def get_user(self, user_id: int) -> User:
        user = self.repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("Usuario nao encontrado")
        return user

    def create_user(self, payload: UserCreate, acting_user: User | None = None) -> User:
        if payload.email.lower().endswith('@integration.example.com'):
            raise ForbiddenError('Domínio reservado à integração.')
        if self.repo.get_by_email(payload.email):
            raise ConflictError("Ja existe um usuario com este e-mail")
        user = User(
            name=payload.name,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        user = self.repo.create(user)
        self.db.add(AuditLog(actor_id=acting_user.id if acting_user else None, action="USER_CREATED", entity_type="user", entity_id=str(user.id), details=user.email))
        return user

    def _ensure_not_last_admin(self, user: User, acting_user: User, action: str) -> None:
        """Impede desativar/rebaixar/excluir o ultimo administrador ativo do sistema."""
        if user.role != UserRole.ADMIN or not user.is_active:
            return
        remaining_admins = self.repo.count_active_admins(exclude_user_id=user.id)
        if remaining_admins == 0:
            raise ConflictError(
                f"Nao e possivel {action}: este e o ultimo administrador ativo do sistema."
            )

    def update_user(self, user_id: int, payload: UserUpdate, acting_user: User) -> User:
        user = self.get_user(user_id)
        reject_integration_user(user)
        data = payload.model_dump(exclude_unset=True)

        if "email" in data and data["email"].lower().endswith("@integration.example.com"):
            raise ForbiddenError("Domínio reservado à integração.")
        if "email" in data and data["email"] != user.email:
            if self.repo.get_by_email(data["email"]):
                raise ConflictError("Ja existe um usuario com este e-mail")

        if "role" in data and data["role"] != user.role and user.role == UserRole.ADMIN:
            self._ensure_not_last_admin(user, acting_user, "alterar o papel deste usuario")
            if user.id == acting_user.id:
                raise ForbiddenError(
                    "Voce nao pode alterar o proprio papel de administrador. "
                    "Peca a outro administrador para realizar esta alteracao."
                )

        if "is_active" in data and data["is_active"] is False:
            if user.id == acting_user.id:
                raise ForbiddenError("Voce nao pode desativar a propria conta.")
            self._ensure_not_last_admin(user, acting_user, "desativar este usuario")

        for field, value in data.items():
            setattr(user, field, value)
        self.db.add(AuditLog(actor_id=acting_user.id, action="USER_UPDATED", entity_type="user", entity_id=str(user.id), details=",".join(data)))
        return self.repo.update(user)

    def update_theme_preference(
        self, user: User, payload: ThemePreferenceUpdate
    ) -> User:
        """Atualiza somente a preferencia visual do proprio usuario autenticado."""
        user.theme_preference = payload.theme_preference
        return self.repo.update(user)

    def reset_password(self, user_id: int, payload: UserPasswordReset, acting_user: User | None = None) -> User:
        user = self.get_user(user_id)
        reject_integration_user(user)
        user.hashed_password = hash_password(payload.new_password)
        user.must_change_password=True
        user.session_version+=1
        pending = self.db.scalar(select(PasswordResetRequest).where(PasswordResetRequest.user_id == user.id, PasswordResetRequest.status == "PENDING"))
        if pending:
            pending.status = "RESOLVED"; pending.resolved_at = datetime.now(timezone.utc)
        self.db.add(AuditLog(actor_id=acting_user.id if acting_user else None, action="PASSWORD_RESET", entity_type="user", entity_id=str(user.id)))
        return self.repo.update(user)

    def set_active(self, user_id: int, is_active: bool, acting_user: User) -> User:
        user = self.get_user(user_id)
        reject_integration_user(user)
        if not is_active:
            if user.id == acting_user.id:
                raise ForbiddenError("Voce nao pode desativar a propria conta.")
            self._ensure_not_last_admin(user, acting_user, "desativar este usuario")
        user.is_active = is_active
        self.db.add(AuditLog(actor_id=acting_user.id, action="USER_ACTIVATED" if is_active else "USER_DEACTIVATED", entity_type="user", entity_id=str(user.id)))
        return self.repo.update(user)

    def delete_user(self, user_id: int, acting_user: User) -> None:
        user = self.get_user(user_id)
        reject_integration_user(user)
        if user.id == acting_user.id:
            raise ForbiddenError("Voce nao pode excluir a propria conta.")
        self._ensure_not_last_admin(user, acting_user, "excluir este usuario")
        try:
            self.db.add(AuditLog(actor_id=acting_user.id, action="USER_DELETED", entity_type="user", entity_id=str(user.id), details=user.email))
            self.repo.delete(user)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError(
                "Nao e possivel excluir este usuario: existem solicitacoes, comentarios, "
                "anexos ou historico vinculados a ele. Desative o usuario em vez de exclui-lo."
            )
