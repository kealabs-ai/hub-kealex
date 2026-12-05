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
    original_error = getattr(exc, "orig", None)
    driver_code = getattr(original_error, "errno", None)
    if not isinstance(driver_code, int):
        args = getattr(original_error, "args", ())
        driver_code = args[0] if args and isinstance(args[0], int) else None
    sql_state = getattr(original_error, "sqlstate", None) or getattr(original_error, "pgcode", None)
    if not isinstance(sql_state, str) or len(sql_state) > 5 or not sql_state.isalnum():
        sql_state = None
    logging.getLogger("svc-calculadoras").error(
        "Database operation failed error_type=%s driver_code=%s sql_state=%s",
        type(exc).__name__, driver_code, sql_state,
    )
    return JSONResponse(status_code=503, content={"detail": "Banco de dados temporariamente indisponível"})


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-calculadoras"}
