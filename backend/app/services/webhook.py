"""Bounded webhook delivery with durable leases and background retries."""
import hashlib,hmac,json,time
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
import httpx
from sqlalchemy import select,or_,delete
from app.models.support_sync import SupportOutbox
from app.core.config import settings
from app.database.session import SessionLocal

def configured():
    try:
        url=urlsplit(settings.NEXOTIVA_WEBHOOK_URL)
        return len(settings.NEXOTIVA_WEBHOOK_SECRET)>=32 and bool(url.hostname) and not(url.username or url.password or url.query or url.fragment) and (url.scheme=="https" or (not settings.is_production and url.scheme=="http" and url.hostname in ("localhost","127.0.0.1")))
    except ValueError:return False

def deliver_pending(limit=2):
    if not configured():return
    now=datetime.now(timezone.utc)
    with SessionLocal() as db:
        rows=db.scalars(select(SupportOutbox).where(SupportOutbox.delivered_at.is_(None),SupportOutbox.dead_lettered_at.is_(None),or_(SupportOutbox.next_attempt_at.is_(None),SupportOutbox.next_attempt_at<=now),or_(SupportOutbox.lease_until.is_(None),SupportOutbox.lease_until<now)).order_by(SupportOutbox.created_at,SupportOutbox.id).limit(limit).with_for_update(skip_locked=True)).all()
        payloads=[]
        for row in rows:
            row.lease_until=now+timedelta(seconds=60 + 20*limit)
            payload={"id":row.id,"company_id":row.company_id,"user_id":row.user_id,"ticket_id":row.ticket_id,"kind":row.kind}
            if row.kind in ("mail", "opening"):payload[row.kind]=row.mail_payload
            payloads.append(payload)
        db.commit()
    if not payloads:return
    with httpx.Client(timeout=1.5,follow_redirects=False) as client:
        for payload in payloads:
            data=json.dumps(payload,separators=(",",":"),sort_keys=True).encode()
            timestamp=str(int(time.time()))
            signature=hmac.new(settings.NEXOTIVA_WEBHOOK_SECRET.encode(),timestamp.encode()+b"."+data,hashlib.sha256).hexdigest()
            response=None; error_message=""
            try:
                response=client.post(settings.NEXOTIVA_WEBHOOK_URL,content=data,timeout=20.0 if payload["kind"] in ("mail", "opening") else 1.5,headers={"Content-Type":"application/json","X-Nexotiva-Timestamp":timestamp,"X-Nexotiva-Signature":signature})
            except httpx.RequestError as exc:
                error_message=str(exc)
            if response is not None and 200 <= response.status_code < 300:
                with SessionLocal() as db:
                    row=db.get(SupportOutbox,payload["id"])
                    if row: row.delivered_at=datetime.now(timezone.utc); row.lease_until=None
                    db.commit()
            else:
                with SessionLocal() as db:
                    row=db.get(SupportOutbox,payload["id"])
                    if row:
                        row.attempt_count += 1
                        row.last_error = (str(response.status_code) if response is not None else error_message)[:500]
                        row.lease_until = None
                        if row.attempt_count >= 10: row.dead_lettered_at = datetime.now(timezone.utc)
                        else: row.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=min(3600, 2 ** row.attempt_count * 15))
                    db.commit()
    with SessionLocal() as db:
        db.execute(delete(SupportOutbox).where(SupportOutbox.delivered_at<now-timedelta(days=7)))
        db.commit()
