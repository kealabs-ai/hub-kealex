import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.infrastructure.security.request_context import RequestContextMiddleware

from app.legacy_context import *
from app.api.routes.activity_routes import router as activity_router
from app.api.routes.admin_config_routes import router as admin_config_router
from app.api.routes.agent_routes import router as agent_router
from app.api.routes.ai_routes import router as ai_router
from app.api.routes.auth_routes import router as auth_router
from app.api.routes.certificate_routes import router as certificate_router
from app.api.routes.kea_credits_routes import router as kea_credits_router
from app.api.routes.gestao_routes import router as gestao_router
from app.api.routes.billing_routes import router as billing_router
from app.api.routes.process_routes import router as process_router
from app.api.routes.public_key_routes import router as public_key_router
from app.api.routes.resource_routes import router as resource_router
from app.api.routes.system_routes import router as system_router

app = FastAPI(title="HubKealex API")
app.add_middleware(RequestContextMiddleware)
cors_allowed_origins = [
    origin.strip()
    for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id", "X-Correlation-Id"],
    allow_credentials=True,
)


@app.middleware("http")
async def prevent_document_metadata_caching(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if any(
        path == base or path.startswith(base + "/")
        for base in ("/documentos", "/k1/lex/documentos", "/v1/lex/documentos")
    ):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Pragma"] = "no-cache"
    return response


def startup_event():
    _init_db()


app.add_event_handler("startup", startup_event)
for router in (
    auth_router,
    activity_router,
    system_router,
    process_router,
    resource_router,
    public_key_router,
    ai_router,
    agent_router,
    billing_router,
    admin_config_router,
    certificate_router,
    kea_credits_router,
    gestao_router,
):
    app.include_router(router)
