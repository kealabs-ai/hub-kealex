import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.infrastructure.security.request_context import RequestContextMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.contract_routes import router

app = FastAPI(title="svc-contratos", version="1.0.0")
app.add_middleware(RequestContextMiddleware)
logger = logging.getLogger("svc-contratos")
origins = [value.strip() for value in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if value.strip()]
if "*" in origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id", "X-Correlation-Id", "X-Internal-Service-Key"], expose_headers=["X-Request-Id", "X-Correlation-Id"])
app.include_router(router)


@app.exception_handler(SQLAlchemyError)
async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database operation failed error_type=%s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Banco de dados temporariamente indisponível"},
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-contratos"}
