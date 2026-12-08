"""Regras de negocio de solicitacoes: criacao, atualizacao, transicoes de status, permissoes."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ForbiddenError, NotFoundError, ConflictError
from app.models.user import User
from app.models.nexotiva_ticket import NexotivaTicket
from app.models.enums import HistoryAction, RequestStatus, UserRole
from app.models.request import Request
from app.models.comment import Comment
from app.repositories.request_repository import RequestFilters, RequestRepository
from app.schemas.request import (
    RequestAssigneeUpdate,
    RequestCreate,
    RequestPriorityUpdate,
    RequestStatusUpdate,
    RequestSlaResolutionUpdate,
    RequestUpdate,
    RequestTeamUpdate,
)
from app.services.history_service import HistoryService
from app.services.sla_service import SlaService, as_utc
from app.services.nexotiva_catalog import service_code
from app.services.support_mail import enqueue
from app.models.service_desk import Notification, Team, TeamMember
from sqlalchemy import select


class RequestService:
    # Transicoes de status permitidas. CONCLUIDA e CANCELADA sao estados terminais: uma
    # solicitacao finalizada so pode ser reaberta explicitamente (ABERTA), nunca pulada
    # diretamente para outro estado intermediario sem revisao.
    ALLOWED_TRANSITIONS: dict[RequestStatus, set[RequestStatus]] = {
        RequestStatus.ABERTA: {RequestStatus.EM_ANDAMENTO, RequestStatus.AGUARDANDO, RequestStatus.CANCELADA},
        RequestStatus.EM_ANDAMENTO: {
            RequestStatus.AGUARDANDO, RequestStatus.CONCLUIDA, RequestStatus.CANCELADA, RequestStatus.ABERTA,
        },
        RequestStatus.AGUARDANDO: {RequestStatus.EM_ANDAMENTO, RequestStatus.CANCELADA, RequestStatus.ABERTA},
        RequestStatus.CONCLUIDA: {RequestStatus.ABERTA},
        RequestStatus.CANCELADA: {RequestStatus.ABERTA},
    }

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RequestRepository(db)
        self.history = HistoryService(db)

    @staticmethod
    def _check_version(request,expected):
        if expected is not None and request.version!=expected:
            raise ConflictError("Chamado atualizado por outro usuário. Recarregue antes de editar.")

    def _can_view(self, request: Request, user: User) -> bool:
        if user.role in (UserRole.ADMIN, UserRole.ANALYST):
            return True
        return request.requester_id == user.id or request.assignee_id == user.id

    def _can_edit(self, request: Request, user: User) -> bool:
        if user.role in (UserRole.ADMIN, UserRole.ANALYST):
            return True
        return request.requester_id == user.id and request.status == RequestStatus.ABERTA

    def list_requests(
        self,
        user: User,
        page: int,
        page_size: int,
        search: str | None,
        status: str | None,
        priority: str | None,
        category: str | None,
        requester_id: int | None,
        assignee_id: int | None,
        sort_by: str,
        sort_order: str,
        company_id: str | None = None,
        module_slug: str | None = None,
        origin: str | None = None,
        queue: str | None = None,
        service_code: str | None = None,
    ):
        filters = RequestFilters(
            search=search,
            status=status,  # type: ignore[arg-type]
            priority=priority,  # type: ignore[arg-type]
            category=category,  # type: ignore[arg-type]
            requester_id=requester_id,
            assignee_id=assignee_id,
            company_id=company_id,module_slug=module_slug,origin=origin,queue=queue,service_code=service_code,
        )
        # Usuario comum so pode ver solicitacoes das quais participa
        if user.role == UserRole.USER:
            filters.requester_id = None
            filters.participant_id = user.id
            filters.company_id = None; filters.module_slug = None; filters.origin = None
        skip = (page - 1) * page_size
        items, total = self.repo.list_paginated(filters, skip, page_size, sort_by, sort_order)
        return items, total

    def get_request(self, request_id: int, user: User) -> Request:
        request = self.repo.get_by_id(request_id)
        if not request:
            raise NotFoundError("Solicitacao nao encontrada")
        if not self._can_view(request, user):
            raise ForbiddenError("Voce nao tem permissao para visualizar esta solicitacao")
        return request

    def create_request(self, payload: RequestCreate, user: User) -> Request:
        request = Request(
            title=payload.title,
            description=payload.description,
            category=payload.category,
            priority=payload.priority,
            due_date=payload.due_date,
            requester_id=user.id,
        )
        request = self.repo.create(request)
        SlaService(self.db).apply(request)
        self.history.log(request.id, user.id, HistoryAction.CRIACAO, new_value=request.title)
        return request

    def update_request(self, request_id: int, payload: RequestUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if not self._can_edit(request, user):
            raise ForbiddenError("Voce nao tem permissao para editar esta solicitacao")
        self._check_version(request,payload.expected_version)
        data = payload.model_dump(exclude_unset=True,exclude={'expected_version'})
        if self.db.get(NexotivaTicket, request.id):
            if "description" in data and data["description"] != request.description:
                raise ConflictError("A descrição original da Nexotiva deve ser preservada; use comentários para complementar.")
            if "due_date" in data and data["due_date"] != request.due_date:
                raise ConflictError("Use o ajuste de SLA com justificativa para alterar o prazo.")
        changed_fields = []
        for field, value in data.items():
            if getattr(request, field) != value:
                changed_fields.append(field)
                setattr(request, field, value)
        request = self.repo.update(request)
        if changed_fields:
            self.history.log(
                request.id, user.id, HistoryAction.EDICAO_DADOS, new_value=", ".join(changed_fields)
            )
        return request

    def delete_request(self, request_id: int, user: User) -> None:
        request = self.get_request(request_id, user)
        if user.role != UserRole.ADMIN and request.requester_id != user.id:
            raise ForbiddenError("Voce nao tem permissao para excluir esta solicitacao")
        if self.db.get(NexotivaTicket,request.id):
            raise ConflictError('Chamados da Nexotiva devem ser cancelados, não excluídos')
        self.history.log(request.id, user.id, HistoryAction.EXCLUSAO, previous_value=request.status.value)
        self.repo.soft_delete(request)

    def change_status(self, request_id: int, payload: RequestStatusUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if user.role == UserRole.USER:
            raise ForbiddenError("Apenas analistas e administradores podem alterar o status")
        self._check_version(request,payload.expected_version)
        previous = request.status
        was_waiting = request.sla_paused_at is not None
        old_waiting_reason = request.waiting_reason
        now = datetime.now(timezone.utc)
        integrated = self.db.get(NexotivaTicket, request.id) is not None
        if payload.status == previous and previous in (RequestStatus.CONCLUIDA, RequestStatus.CANCELADA):
            return request
        if integrated and payload.status == RequestStatus.CONCLUIDA and not (payload.reason or "").strip():
            raise AppError("Informe a resolução pública do chamado")
        if payload.status == RequestStatus.AGUARDANDO and not (payload.reason or "").strip():
            raise AppError("Informe o motivo da espera")
        if payload.status == RequestStatus.CANCELADA and not (payload.reason or "").strip():
            raise AppError("Informe o motivo do cancelamento")
        if payload.status != previous and payload.status not in self.ALLOWED_TRANSITIONS.get(previous, set()):
            raise AppError(
                f"Transicao de status invalida: nao e possivel ir de {previous.value} para {payload.status.value}."
            )
        # Acceptance is a public first response, not merely an internal status change.
        accepted = integrated and payload.status == RequestStatus.EM_ANDAMENTO and (
            previous == RequestStatus.ABERTA or (previous == RequestStatus.EM_ANDAMENTO and request.first_response_at is None)
        )
        refused = integrated and previous == RequestStatus.ABERTA and payload.status == RequestStatus.CANCELADA
        if accepted or refused:
            message = (
                "Chamado aceito pela equipe Nexotiva. Seu atendimento está em andamento."
                if accepted else "Chamado recusado pela equipe Nexotiva. Justificativa: " + payload.reason.strip()
            )
            self.db.add(Comment(request_id=request.id, author_id=user.id, content=message, public_reply=True))
            request.first_response_at = request.first_response_at or now
        request.status = payload.status
        if payload.status == RequestStatus.CONCLUIDA:
            request.completed_at = now
            request.first_resolved_at = request.first_resolved_at or now
            if integrated:
                self.db.add(Comment(request_id=request.id, author_id=user.id, content="Resolução: "+payload.reason.strip(), public_reply=True))
                request.first_response_at = request.first_response_at or now
        else:
            if previous in (RequestStatus.CONCLUIDA, RequestStatus.CANCELADA) and payload.status == RequestStatus.ABERTA:
                request.reopened_count += 1
            request.completed_at = None
        sla = SlaService(self.db)
        if payload.status == RequestStatus.AGUARDANDO:
            request.waiting_reason = payload.reason[:200] if payload.reason else None
            if payload.waiting_for_customer:
                sla.pause(request, now)
            elif request.sla_paused_at is not None:
                sla.resume(request, now)
        else:
            if previous == RequestStatus.AGUARDANDO:
                sla.resume(request, now)
            request.waiting_reason = None
        request.cancellation_reason = payload.reason.strip() if payload.status == RequestStatus.CANCELADA and payload.reason else None
        request = self.repo.update(request)
        action = HistoryAction.ALTERACAO_STATUS
        if payload.status == RequestStatus.CONCLUIDA:
            action = HistoryAction.CONCLUSAO
        elif payload.status == RequestStatus.CANCELADA:
            action = HistoryAction.CANCELAMENTO
        self.history.log(request.id, user.id, action, previous_value=previous.value, new_value=(payload.status.value + (" — " + payload.reason.strip() if payload.reason else ""))[:500])
        if integrated:
            if previous in (RequestStatus.CONCLUIDA, RequestStatus.CANCELADA) and payload.status == RequestStatus.ABERTA:
                enqueue(self.db, request, "reopened")
            elif payload.status == RequestStatus.CONCLUIDA and previous != payload.status:
                enqueue(self.db, request, "completed", payload.reason.strip())
            elif payload.status == RequestStatus.CANCELADA and previous != payload.status:
                enqueue(self.db, request, "cancelled", payload.reason.strip())
            elif payload.status == RequestStatus.AGUARDANDO and payload.waiting_for_customer and (
                previous != payload.status or not was_waiting or old_waiting_reason != request.waiting_reason
            ):
                enqueue(self.db, request, "waiting", payload.reason.strip())
            elif accepted or (previous == RequestStatus.AGUARDANDO and payload.status == RequestStatus.EM_ANDAMENTO):
                enqueue(self.db, request, "started")
        return request

    def change_priority(self, request_id: int, payload: RequestPriorityUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if user.role == UserRole.USER:
            raise ForbiddenError("Apenas analistas e administradores podem alterar a prioridade")
        self._check_version(request,payload.expected_version)
        previous = request.priority
        link = self.db.get(NexotivaTicket, request.id)
        if link and (not payload.reason or not payload.reason.strip()):
            raise ConflictError('Informe a justificativa da criticidade')
        if link and payload.priority.value == 'NAO_CLASSIFICADA':
            raise ConflictError('Selecione uma criticidade válida')
        request.priority = payload.priority
        old_response, old_resolution = request.sla_response_due_at, request.sla_resolution_due_at
        if link and (link.service_code or service_code(request.description)) == "NX.002":
            SlaService(self.db).apply(request)
        request = self.repo.update(request)
        if (old_response, old_resolution) != (request.sla_response_due_at, request.sla_resolution_due_at):
            self.history.log(request.id, user.id, HistoryAction.EDICAO_DADOS, previous_value=f"SLA: resposta {old_response}; resolução {old_resolution}", new_value=f"SLA: resposta {request.sla_response_due_at}; resolução {request.sla_resolution_due_at}")
        self.history.log(
            request.id,
            user.id,
            HistoryAction.ALTERACAO_PRIORIDADE,
            previous_value=previous.value,
            new_value=(payload.priority.value + (' — ' + payload.reason.strip() if payload.reason else ''))[:500],
        )
        if link and old_resolution != request.sla_resolution_due_at and request.sla_resolution_due_at:
            enqueue(self.db, request, "deadline", previous_due=old_resolution)
        return request

    def change_resolution_sla(self, request_id: int, payload: RequestSlaResolutionUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if user.role not in (UserRole.ADMIN, UserRole.ANALYST):
            raise ForbiddenError("Apenas a equipe de atendimento pode ajustar o SLA")
        self._check_version(request, payload.expected_version)
        if request.service_code not in ("NX.003", "NX.004"):
            raise ConflictError("Ajuste individual permitido somente para novos módulos e melhorias")
        if request.status in (RequestStatus.CONCLUIDA, RequestStatus.CANCELADA):
            raise ConflictError("Chamado encerrado")
        if request.sla_paused_at is not None:
            raise ConflictError("Retome o atendimento antes de ajustar o prazo")
        reason = payload.reason.strip()
        if len(reason) < 3:
            raise AppError("Informe uma justificativa válida")
        sla = SlaService(self.db)
        policy = sla.select_policy(request)
        if not policy:
            raise ConflictError("Chamado sem política de SLA ativa")
        if payload.resolution_minutes < policy.response_minutes:
            raise AppError("Resolução não pode ser menor que o SLA de primeira resposta")
        previous = request.sla_resolution_due_at
        previous_minutes = request.sla_resolution_override_minutes
        request.sla_resolution_override_minutes = payload.resolution_minutes
        sla.apply(request)
        if previous == request.sla_resolution_due_at and previous_minutes == payload.resolution_minutes:
            return request
        # Notices are public, but do not count as the first support response.
        due = as_utc(request.sla_resolution_due_at).astimezone(ZoneInfo("America/Campo_Grande"))
        self.db.add(Comment(request_id=request.id, author_id=user.id, public_reply=True,
            content=f"Prazo estimado de resolução atualizado para {due:%d/%m/%Y %H:%M} (Campo Grande). Justificativa: {reason}"))
        self.repo.update(request)
        self.history.log(request.id, user.id, HistoryAction.EDICAO_DADOS,
            previous_value=f"SLA resolução: {previous}",
            new_value=f"SLA resolução: {request.sla_resolution_due_at} — {reason}"[:500])
        if previous != request.sla_resolution_due_at:
            enqueue(self.db, request, "deadline", reason, previous_due=previous)
        return request

    def change_assignee(self, request_id: int, payload: RequestAssigneeUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if user.role == UserRole.USER:
            raise ForbiddenError("Apenas analistas e administradores podem atribuir responsavel")
        if payload.assignee_id is not None:
            assignee=self.db.get(User,payload.assignee_id)
            if not assignee or not assignee.is_active or assignee.integration_identity or assignee.role not in (UserRole.ADMIN, UserRole.ANALYST):
                raise ConflictError('Responsável indisponível')
            if request.team_id and not self.db.scalar(select(TeamMember).where(TeamMember.team_id == request.team_id, TeamMember.user_id == assignee.id)):
                raise ConflictError("O responsável precisa pertencer à equipe do chamado")
        self._check_version(request,payload.expected_version)
        previous = request.assignee_id
        request.assignee_id = payload.assignee_id
        request = self.repo.update(request)
        self.history.log(
            request.id,
            user.id,
            HistoryAction.MUDANCA_RESPONSAVEL,
            previous_value=str(previous) if previous else None,
            new_value=str(payload.assignee_id) if payload.assignee_id else None,
        )
        if payload.assignee_id and payload.assignee_id != previous:
            self.db.add(Notification(user_id=payload.assignee_id, request_id=request.id, title=f"Chamado #{request.id} atribuído a você", message=request.title, kind="ASSIGNMENT"))
        return request

    def change_team(self, request_id: int, payload: RequestTeamUpdate, user: User) -> Request:
        request = self.get_request(request_id, user)
        if user.role == UserRole.USER:
            raise ForbiddenError("Apenas a equipe de atendimento pode transferir chamados")
        self._check_version(request, payload.expected_version)
        if payload.team_id is not None:
            team = self.db.get(Team, payload.team_id)
            if not team or not team.is_active:
                raise ConflictError("Equipe indisponível")
        previous = request.team_id
        request.team_id = payload.team_id
        if request.assignee_id and payload.team_id and not self.db.scalar(select(TeamMember).where(TeamMember.team_id == payload.team_id, TeamMember.user_id == request.assignee_id)):
            request.assignee_id = None
        request = self.repo.update(request)
        self.history.log(request.id, user.id, HistoryAction.EDICAO_DADOS, previous_value=f"equipe:{previous}", new_value=f"equipe:{payload.team_id}")
        return request
