"""Administration of teams/SLA plus notifications and audit views."""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies.auth import get_current_user, require_admin, require_analyst_or_admin
from app.api.dependencies.db import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import UserRole
from app.models.service_desk import AuditLog, Notification, SlaPolicy, Team, TeamMember
from app.models.user import User
from app.models.request import Request
from app.models.enums import RequestStatus
from app.services.sla_service import SlaService
from app.schemas.service_desk import AuditOut, NotificationOut, SlaPolicyInput, SlaPolicyOut, TeamInput, TeamOut

router = APIRouter(tags=["Service desk"])


def team_out(team: Team) -> TeamOut:
    return TeamOut(id=team.id, name=team.name, description=team.description, is_active=team.is_active, member_ids=[m.user_id for m in team.members])


@router.get("/teams", response_model=list[TeamOut])
def list_teams(db: Session = Depends(get_db), _: User = Depends(require_analyst_or_admin)):
    return [team_out(t) for t in db.scalars(select(Team).options(selectinload(Team.members)).order_by(Team.name))]


@router.post("/teams", response_model=TeamOut, status_code=201)
def create_team(body: TeamInput, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    if db.scalar(select(Team).where(func.lower(Team.name) == body.name.lower())):
        raise ConflictError("Já existe uma equipe com este nome")
    valid = set(db.scalars(select(User.id).where(User.id.in_(body.member_ids), User.role.in_([UserRole.ADMIN, UserRole.ANALYST]), User.is_active.is_(True))))
    team = Team(name=body.name, description=body.description, is_active=body.is_active)
    db.add(team); db.flush()
    team.members = [TeamMember(user_id=uid) for uid in valid]
    db.add(AuditLog(actor_id=actor.id, action="TEAM_CREATED", entity_type="team", entity_id=str(team.id), details=json.dumps({"name": team.name})))
    db.flush(); db.refresh(team)
    return team_out(team)


@router.put("/teams/{team_id}", response_model=TeamOut)
def update_team(team_id: int, body: TeamInput, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    team = db.scalar(select(Team).options(selectinload(Team.members)).where(Team.id == team_id))
    if not team: raise NotFoundError("Equipe não encontrada")
    duplicate = db.scalar(select(Team).where(func.lower(Team.name) == body.name.lower(), Team.id != team_id))
    if duplicate: raise ConflictError("Já existe uma equipe com este nome")
    valid = set(db.scalars(select(User.id).where(User.id.in_(body.member_ids), User.role.in_([UserRole.ADMIN, UserRole.ANALYST]), User.is_active.is_(True))))
    team.name, team.description, team.is_active = body.name, body.description, body.is_active
    team.members = [TeamMember(user_id=uid) for uid in valid]
    db.add(AuditLog(actor_id=actor.id, action="TEAM_UPDATED", entity_type="team", entity_id=str(team.id)))
    db.flush(); db.refresh(team)
    return team_out(team)


@router.get("/sla-policies", response_model=list[SlaPolicyOut])
def list_sla(db: Session = Depends(get_db), _: User = Depends(require_analyst_or_admin)):
    return list(db.scalars(select(SlaPolicy).order_by(SlaPolicy.name)))


@router.post("/sla-policies", response_model=SlaPolicyOut, status_code=201)
def create_sla(body: SlaPolicyInput, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    if db.scalar(select(SlaPolicy).where(func.lower(SlaPolicy.name) == body.name.lower())):
        raise ConflictError("Já existe uma política de SLA com este nome")
    policy = SlaPolicy(**body.model_dump()); db.add(policy); db.flush()
    db.add(AuditLog(actor_id=actor.id, action="SLA_CREATED", entity_type="sla_policy", entity_id=str(policy.id)))
    return policy


@router.post("/sla-policies/recalculate")
def recalculate_sla(db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    service = SlaService(db); count = 0
    for request in db.scalars(select(Request).where(Request.is_deleted.is_(False), Request.status.notin_([RequestStatus.CONCLUIDA, RequestStatus.CANCELADA]))):
        service.apply(request, request.created_at); count += 1
    db.add(AuditLog(actor_id=actor.id, action="SLA_RECALCULATED", entity_type="request", details=json.dumps({"count": count})))
    db.flush()
    return {"message": "SLA recalculado", "updated": count}


@router.put("/sla-policies/{policy_id}", response_model=SlaPolicyOut)
def update_sla(policy_id: int, body: SlaPolicyInput, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    policy = db.get(SlaPolicy, policy_id)
    if not policy: raise NotFoundError("Política de SLA não encontrada")
    duplicate = db.scalar(
        select(SlaPolicy).where(
            func.lower(SlaPolicy.name) == body.name.lower(),
            SlaPolicy.id != policy_id,
        )
    )
    if duplicate:
        raise ConflictError("Já existe uma política de SLA com este nome")
    for key, value in body.model_dump().items(): setattr(policy, key, value)
    db.add(AuditLog(actor_id=actor.id, action="SLA_UPDATED", entity_type="sla_policy", entity_id=str(policy.id)))
    db.flush(); return policy


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list(db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(limit)))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def read_notification(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id))
    if not item: raise NotFoundError("Notificação não encontrada")
    item.read_at = datetime.now(timezone.utc); db.flush(); return item


@router.post("/notifications/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    for item in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))): item.read_at = now
    return {"message": "Notificações marcadas como lidas"}


@router.get("/audit-logs", response_model=list[AuditOut], dependencies=[Depends(require_admin)])
def audit_logs(limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    return list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)))
