"""Ponto de entrada da aplicacao FastAPI."""
from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI, Request, HTTPException
from sqlalchemy import text
from app.database.session import engine
from starlette.concurrency import run_in_threadpool
from app.services import webhook
from uuid import uuid4
from time import perf_counter
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.core.config import settings
from app.core.exceptions import AppError, app_error_handler, unhandled_exception_handler
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)

# Falha rapido: se ENVIRONMENT=production e alguma configuracao insegura de exemplo ainda
# estiver em uso (SECRET_KEY, senha do admin, credenciais padrao do banco, CORS aberto),
# a aplicacao nao deve nem iniciar o servidor.
settings.validate_for_production()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.core.rate_limit import login_limiter
    login_limiter.reset()
    logger.info("Central de Solicitacoes API iniciada em modo %s", settings.ENVIRONMENT)
    async def webhook_worker():
        while True:
            try:
                await run_in_threadpool(webhook.deliver_pending, 20)
            except Exception:
                logger.exception("Falha no worker de webhooks; nova tentativa será realizada")
            await asyncio.sleep(15)
    task = asyncio.create_task(webhook_worker()) if webhook.configured() else None
    yield
    if task:
        task.cancel()
        try: await task
        except asyncio.CancelledError: pass
    logger.info("Central de Solicitacoes API finalizada")


app = FastAPI(
    title="Central de Solicitacoes - API",
    description="API para gerenciamento de solicitacoes internas (chamados).",
    version="0.1.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

@app.middleware("http")
async def request_metadata(request:Request,call_next):
    start=perf_counter()
    response=await call_next(request)
    response.headers["X-Request-ID"]=str(uuid4())
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"]="default-src 'none'; frame-ancestors 'none'"
    if settings.is_production: response.headers["Strict-Transport-Security"]="max-age=31536000; includeSubDomains"
    if not response.headers.get("content-type","").startswith("text/event-stream"):
        response.headers["Cache-Control"]="no-store"
    if webhook.configured() and not request.url.path.endswith("/outbox/process") and response.status_code<300 and (request.method in ("POST","PUT","PATCH","DELETE") or request.url.path.endswith("/sync/version")):
        try:await run_in_threadpool(webhook.deliver_pending)
        except Exception:logger.warning("Entrega de webhook adiada; outbox preservada")
    logger.info("route=%s method=%s status=%d ms=%.1f",getattr(request.scope.get("route"),"path","unknown"),request.method,response.status_code,(perf_counter()-start)*1000)
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Status"], summary="Verifica se a API esta no ar")
def root() -> dict[str, str]:
    return {"status": "ok", "service": "central-solicitacoes-api"}


@app.get("/health", tags=["Status"], summary="Health check para orquestradores")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/ready", include_in_schema=False)
def ready() -> dict[str, str]:
    try:
        with engine.connect() as connection: connection.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(503, "database unavailable") from exc
    return {"status": "ready", "database": "ok"}
