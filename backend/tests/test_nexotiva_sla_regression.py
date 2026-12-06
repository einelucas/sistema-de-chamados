from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.core.config import settings
from app.models.request import Request
from app.models.service_desk import SlaPolicy
from app.services.sla_service import SlaService, add_business_minutes, business_seconds_between
from app.services.nexotiva_catalog import SERVICES

@pytest.mark.parametrize("code,response,resolution", [
    ("NX.001",120,480), ("NX.002",120,1200), ("NX.003",480,7200),
    ("NX.004",480,4200), ("NX.005",240,600),
])
def test_service_intake(client, db_session, monkeypatch, code, response, resolution):
    monkeypatch.setattr(settings, "NEXOTIVA_INTEGRATION_TOKEN", "x"*40)
    policy = SlaPolicy(name=code,service_code=code,response_minutes=response,resolution_minutes=resolution)
    db_session.add(policy)
    db_session.commit()
    description = "Serviço: "+code+" — "+SERVICES[code]+"\n\nDescrição do chamado"
    if code == "NX.002":
        description += "\n\nImpacto na operação: Afeta toda a empresa"
    body = dict(company_id=str(uuid4()),company_name="Empresa A",user_id=str(uuid4()),user_name="Cliente",
        user_email="cliente@example.com",module_slug="geral",module_name="Geral",client_request_id=str(uuid4()),
        title="Solicitação teste",description=description,category="TI",priority="CRITICA")
    url="/api/v1/integrations/nexotiva/tickets"
    headers={"Authorization":"Bearer "+"x"*40}
    result=client.post(url,json=body,headers=headers)
    assert result.status_code==201,result.text
    data=result.json()
    assert data["priority"]=="NAO_CLASSIFICADA"
    assert data["service_code"]==code
    row=db_session.get(Request,data["id"])
    assert row.sla_policy_id==policy.id
    assert data["sla_response_due_at"] and data["sla_resolution_due_at"]
    assert client.post(url,json=body,headers=headers).json()["id"]==row.id

def test_pause_uses_business_seconds_and_preserves_response(db_session):
    policy=SlaPolicy(name="Comercial",response_minutes=120,resolution_minutes=480)
    db_session.add(policy)
    db_session.flush()
    friday=datetime(2026,12,4,21,tzinfo=timezone.utc)
    monday=datetime(2026,12,7,13,tzinfo=timezone.utc)
    assert business_seconds_between(friday,monday,policy)==7200
    request=Request(sla_policy_id=policy.id,sla_paused_at=friday,sla_paused_seconds=0,
        sla_response_due_at=monday,sla_resolution_due_at=monday)
    SlaService(db_session).resume(request,monday)
    assert request.sla_response_due_at==monday
    assert request.sla_resolution_due_at==add_business_minutes(monday,120,policy)
    assert request.sla_paused_seconds==7200

def test_holiday_excluded_from_both_clocks(db_session):
    policy=SlaPolicy(name="Com feriado",response_minutes=120,resolution_minutes=480,holiday_dates=["2026-12-07"])
    db_session.add(policy)
    db_session.flush()
    friday=datetime(2026,12,4,21,tzinfo=timezone.utc)
    tuesday=datetime(2026,12,8,13,tzinfo=timezone.utc)
    assert add_business_minutes(friday,120,policy)==tuesday
    assert business_seconds_between(friday,tuesday,policy)==7200

def test_resolution_adjustment_public_message_and_completion(client, db_session, admin_user, monkeypatch):
    from tests.conftest import auth_headers
    monkeypatch.setattr(settings, "NEXOTIVA_INTEGRATION_TOKEN", "x"*40)
    db_session.add(SlaPolicy(name="NX.003",service_code="NX.003",response_minutes=480,resolution_minutes=7200))
    db_session.commit()
    scope={"company_id":str(uuid4()),"user_id":str(uuid4())}
    headers={"Authorization":"Bearer "+"x"*40}
    url="/api/v1/integrations/nexotiva/tickets"
    body={**scope,"company_name":"Empresa A","user_name":"Cliente","user_email":"cliente@example.com",
        "module_slug":"geral","module_name":"Geral","client_request_id":str(uuid4()),"title":"Novo módulo",
        "description":"Serviço: NX.003 — Solicitar novo módulo\\n\\nObjetivo do módulo: teste","category":"OUTROS"}
    result=client.post(url,json=body,headers=headers)
    assert result.status_code==201,result.text
    tid=result.json()["id"]
    original=result.json()["sla_response_due_at"]
    admin=auth_headers(client,admin_user.email)
    route=f"/api/v1/requests/{tid}"
    adjusted=client.patch(route+"/sla-resolution",headers=admin,json={"resolution_minutes":9600,"reason":"Escopo ampliado pelo cliente"})
    assert adjusted.status_code==200,adjusted.text
    assert adjusted.json()["sla_response_due_at"]==original
    assert adjusted.json()["sla_resolution_override_minutes"]==9600
    assert adjusted.json()["first_response_at"] is None
    replies=client.get(f"{url}/{tid}/comments",headers=headers,params=scope).json()
    assert any("Escopo ampliado" in r["content"] for r in replies)
    assert client.patch(route+"/status",headers=admin,json={"status":"EM_ANDAMENTO"}).status_code==200
    assert client.patch(route+"/status",headers=admin,json={"status":"CONCLUIDA"}).status_code==400
    completed=client.patch(route+"/status",headers=admin,json={"status":"CONCLUIDA","reason":"Módulo entregue"})
    assert completed.status_code==200,completed.text
    assert completed.json()["first_response_at"] is not None
    assert any("Módulo entregue" in r["content"] for r in client.get(f"{url}/{tid}/comments",headers=headers,params=scope).json())
