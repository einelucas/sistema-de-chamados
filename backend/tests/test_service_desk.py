from datetime import datetime, timezone

from app.models.enums import RequestCategory, RequestPriority
from app.models.request import Request
from app.models.service_desk import SlaPolicy
from app.services.sla_service import SlaService, add_business_minutes
from tests.conftest import auth_headers


def test_business_sla_skips_weekend(db_session):
    policy = SlaPolicy(name="Comercial", response_minutes=120, resolution_minutes=480, business_start_hour=8, business_end_hour=18, weekdays="0,1,2,3,4")
    start = datetime(2026, 12, 4, 21, 0, tzinfo=timezone.utc)  # Friday, 17:00 in Campo Grande
    assert add_business_minutes(start, 120, policy) == datetime(2026, 12, 7, 13, 0, tzinfo=timezone.utc)


def test_team_only_accepts_support_users(client, admin_user, analyst_user, common_user):
    headers = auth_headers(client, admin_user.email)
    response = client.post("/api/v1/teams", headers=headers, json={"name": "Suporte", "member_ids": [analyst_user.id, common_user.id], "is_active": True})
    assert response.status_code == 201
    assert response.json()["member_ids"] == [analyst_user.id]


def test_sla_policy_is_applied_to_new_request(client, db_session, admin_user, common_user):
    db_session.add(SlaPolicy(name="Crítica TI", priority="CRITICA", category="TI", response_minutes=30, resolution_minutes=240, business_start_hour=0, business_end_hour=24, weekdays="0,1,2,3,4,5,6"))
    db_session.commit()
    response = client.post("/api/v1/requests", headers=auth_headers(client, common_user.email), json={"title": "Serviço indisponível", "description": "O sistema não inicia", "category": "TI", "priority": "CRITICA"})
    assert response.status_code == 201
    body = response.json()
    assert body["sla_response_due_at"] is not None
    assert body["sla_resolution_due_at"] is not None


def test_forgot_password_is_non_enumerable(client, admin_user):
    existing = client.post("/api/v1/auth/forgot-password", json={"email": admin_user.email})
    missing = client.post("/api/v1/auth/forgot-password", json={"email": "missing@example.com"})
    assert existing.status_code == missing.status_code == 200
    assert existing.json() == missing.json()
