import logging
import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from app.api.routes.audiencia_routes import router
from app.infrastructure.security.request_context import RequestContextMiddleware
app = FastAPI(title="svc-audiencia", version="1.0.0")
app.add_middleware(RequestContextMiddleware)
origins = [v.strip() for v in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if v.strip()]
if "*" in origins: raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "X-Request-Id", "X-Correlation-Id"], expose_headers=["X-Request-Id", "X-Correlation-Id"])
app.include_router(router)
@app.exception_handler(SQLAlchemyError)
async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    original = getattr(exc, "orig", None)
    code = getattr(original, "errno", None)
    if not isinstance(code, int):
        args = getattr(original, "args", ())
        code = args[0] if args and isinstance(args[0], int) else None
    state = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    if not isinstance(state, str) or len(state) > 5 or not state.isalnum(): state = None
    logging.getLogger("svc-audiencia").error("Database operation failed error_type=%s driver_code=%s sql_state=%s", type(exc).__name__, code, state)
    return JSONResponse(status_code=503, content={"detail": "Banco de dados temporariamente indisponível"})
@app.get("/health")
def health(): return {"status": "ok", "service": "svc-audiencia"}
