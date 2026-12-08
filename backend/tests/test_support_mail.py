from uuid import uuid4
from sqlalchemy import select
from app.core.config import settings
from app.models.support_sync import SupportOutbox
from app.models.service_desk import SlaPolicy
from tests.conftest import auth_headers


def test_lifecycle_outbox(client,db_session,admin_user,monkeypatch):
    monkeypatch.setattr(settings,"NEXOTIVA_INTEGRATION_TOKEN","x"*40)
    monkeypatch.setattr(settings,"NEXOTIVA_WEBHOOK_URL","https://example.test/webhook")
    db_session.add(SlaPolicy(name="Melhoria",service_code="NX.004",response_minutes=480,resolution_minutes=4200))
    db_session.commit()
    base="/api/v1/integrations/nexotiva/tickets"
    auth={"Authorization":"Bearer "+"x"*40}
    body=dict(company_id=str(uuid4()),company_name="Empresa",user_id=str(uuid4()),user_name="Cliente",
              user_email="client@example.com",module_slug="geral",module_name="Geral",client_request_id=str(uuid4()),
              title="Melhoria",description="Serviço: NX.004 — Solicitar melhoria",category="OUTROS")
    scope={k:body[k] for k in ("company_id","user_id")}
    admin=auth_headers(client,admin_user.email)
    res=client.post(base,json=body,headers=auth)
    assert res.status_code==201,res.text
    tid=res.json()["id"]
    openings=db_session.scalars(select(SupportOutbox).where(SupportOutbox.kind=="opening")).all()
    assert len(openings)==1 and openings[0].ticket_id==tid
    assert openings[0].mail_payload["title"]=="Melhoria"
    # HTTP response loss: repeating the client ID returns the existing ticket and event.
    assert client.post(base,json=body,headers=auth).json()["id"]==tid
    assert len(db_session.scalars(select(SupportOutbox).where(SupportOutbox.kind=="opening")).all())==1
    assert client.post(base+"/outbox/process").status_code==401
    url=f"/api/v1/requests/{tid}"
    def status(value,**kw):
        res=client.patch(url+"/status",json={"status":value,**kw},headers=admin)
        assert res.status_code==200,res.text
    def events():
        return [x.mail_payload for x in db_session.scalars(select(SupportOutbox).where(SupportOutbox.kind=="mail").order_by(SupportOutbox.created_at))]
    assert events()==[]
    status("EM_ANDAMENTO")
    status("EM_ANDAMENTO")
    res=client.patch(url+"/sla-resolution",json={"resolution_minutes":4800,"reason":"Escopo revisado"},headers=admin)
    assert res.status_code==200,res.text
    assert client.patch(url+"/sla-resolution",json={"resolution_minutes":4800,"reason":"Escopo revisado"},headers=admin).status_code==200
    res=client.post(url+"/comments",json={"content":"Privado","public_reply":False},headers=admin)
    assert res.status_code==201,res.text
    res=client.post(url+"/comments",json={"content":"Público","public_reply":True},headers=admin)
    assert res.status_code==201,res.text
    status("AGUARDANDO",reason="Aguardando fornecedor",waiting_for_customer=False)
    status("AGUARDANDO",reason="Enviar referência",waiting_for_customer=True)
    status("AGUARDANDO",reason="Enviar referência",waiting_for_customer=True)
    reply={"content":"Enviado","client_request_id":str(uuid4())}
    for _ in range(2):
        res=client.post(f"{base}/{tid}/comments",params=scope,json=reply,headers=auth)
        assert res.status_code==201,res.text
    status("CONCLUIDA",reason="Implementação entregue")
    status("CONCLUIDA",reason="Implementação entregue")
    status("ABERTA")
    status("CANCELADA",reason="Solicitação cancelada")
    observed=events()
    assert [x["event"] for x in observed]==["started","deadline","support_reply","waiting","customer_reply","completed","reopened","cancelled"]
    assert observed[1]["previous_due_at"] != observed[1]["due_at"]
    assert observed[1]["detail"]=="Escopo revisado"
    assert observed[3]["detail"]=="Enviar referência"
    assert observed[5]["detail"]=="Implementação entregue"
    assert observed[5]["completed_at"]
    assert all("Privado" not in str(x) for x in observed)
