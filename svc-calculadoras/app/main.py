import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from app.infrastructure.security.request_context import RequestContextMiddleware

from app.api.routes.calculation_routes import router

app = FastAPI(title="svc-calculadoras", version="1.0.0")
app.add_middleware(RequestContextMiddleware)
origins = [value.strip() for value in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if value.strip()]
if "*" in origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id", "X-Correlation-Id", "X-Internal-Service-Key"], expose_headers=["X-Request-Id", "X-Correlation-Id"])
app.include_router(router)


@app.exception_handler(SQLAlchemyError)
async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logging.getLogger("svc-calculadoras").error("Database operation failed error_type=%s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Banco de dados temporariamente indisponível"})


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-calculadoras"}
