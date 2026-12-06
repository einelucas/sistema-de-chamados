"""Rotas de gerenciamento de solicitacoes."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.api.dependencies.db import get_db
from app.models.enums import RequestCategory, RequestPriority, RequestStatus
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.request import (
    RequestAssigneeUpdate,
    RequestCreate,
    RequestListItem,
    RequestOut,
    RequestPriorityUpdate,
    RequestStatusUpdate,
    RequestSlaResolutionUpdate,
    RequestUpdate,
    RequestTeamUpdate,
)
from app.services.request_service import RequestService
from app.services.sla_service import SlaService
from app.utils.pagination import total_pages

router = APIRouter(prefix="/requests", tags=["Solicitacoes"])


@router.get("", response_model=PaginatedResponse[RequestListItem], summary="Lista solicitacoes com filtros")
def list_requests(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    status: RequestStatus | None = Query(default=None),
    priority: RequestPriority | None = Query(default=None),
    category: RequestCategory | None = Query(default=None),
    requester_id: int | None = Query(default=None),
    assignee_id: int | None = Query(default=None),
    company_id: str | None = Query(default=None, max_length=36),
    module_slug: str | None = Query(default=None, max_length=100),
    origin: str | None = Query(default=None, pattern="^(nexotiva|internal)$"),
    queue: str | None = Query(default=None, pattern="^(unassigned|overdue|at_risk)$"),
    service_code: str | None = Query(default=None, pattern=r"^NX\.00[1-5]$"),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RequestListItem]:
    items, total = RequestService(db).list_requests(
        current_user, page, page_size, search, status, priority, category,
        requester_id, assignee_id, sort_by, sort_order, company_id, module_slug, origin, queue, service_code,
    )
    return PaginatedResponse(
        items=[RequestListItem.model_validate(r).model_copy(update={"sla_state": SlaService.state(r)}) for r in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages(total, page_size),
    )


@router.get("/contexts", summary="Empresas e módulos de atendimento")
def list_contexts(current_user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    from sqlalchemy import select
    from app.models.nexotiva_ticket import NexotivaTicket
    from app.models.enums import UserRole
    if current_user.role not in (UserRole.ADMIN,UserRole.ANALYST):
        return []
    rows=db.execute(select(NexotivaTicket.company_id,NexotivaTicket.company_name,NexotivaTicket.module_slug,NexotivaTicket.module_name).distinct().order_by(NexotivaTicket.company_name,NexotivaTicket.module_name))
    return [{"company_id":r[0],"company_name":r[1],"module_slug":r[2],"module_name":r[3]} for r in rows]

@router.post("", response_model=RequestOut, status_code=201, summary="Cria uma nova solicitacao")
def create_request(
    payload: RequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RequestService(db).create_request(payload, current_user)


@router.get("/{request_id}", response_model=RequestOut, summary="Detalha uma solicitacao")
def get_request(request_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = RequestService(db).get_request(request_id, current_user)
    return RequestOut.model_validate(item).model_copy(update={"sla_state": SlaService.state(item)})


@router.put("/{request_id}", response_model=RequestOut, summary="Atualiza os dados de uma solicitacao")
def update_request(
    request_id: int,
    payload: RequestUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RequestService(db).update_request(request_id, payload, current_user)


@router.delete("/{request_id}", response_model=MessageResponse, summary="Exclui (logicamente) uma solicitacao")
def delete_request(request_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    RequestService(db).delete_request(request_id, current_user)
    return MessageResponse(message="Solicitacao removida com sucesso")


@router.patch("/{request_id}/status", response_model=RequestOut, summary="Altera o status da solicitacao")
def change_status(
    request_id: int,
    payload: RequestStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RequestService(db).change_status(request_id, payload, current_user)


@router.patch("/{request_id}/priority", response_model=RequestOut, summary="Altera a prioridade da solicitacao")
def change_priority(
    request_id: int,
    payload: RequestPriorityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RequestService(db).change_priority(request_id, payload, current_user)


@router.patch("/{request_id}/sla-resolution", response_model=RequestOut, summary="Ajusta prazo estimado de resolução")
def change_resolution_sla(request_id: int, payload: RequestSlaResolutionUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return RequestService(db).change_resolution_sla(request_id, payload, current_user)


@router.patch("/{request_id}/assignee", response_model=RequestOut, summary="Atribui um responsavel a solicitacao")
def change_assignee(
    request_id: int,
    payload: RequestAssigneeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return RequestService(db).change_assignee(request_id, payload, current_user)


@router.patch("/{request_id}/team", response_model=RequestOut, summary="Transfere a solicitação para uma equipe")
def change_team(request_id: int, payload: RequestTeamUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return RequestService(db).change_team(request_id, payload, current_user)
