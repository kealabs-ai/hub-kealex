import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.debug_routes import router as debug_router
from app.api.routes.phase_routes import router as phase_router
from app.api.routes.process_routes import router as process_router
from app.api.routes.process_client_routes import router as process_client_router
from app.api.routes.tracked_process_routes import router as tracked_process_router, v1_router as tracked_process_v1_router
from app.infrastructure.database.models.processo_model import Base
from app.infrastructure.database.session import engine

logging.basicConfig(
    level=logging.DEBUG if os.getenv("KEALEX_DEBUG", "false").lower() == "true" else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
for _logger_name in ("sqlalchemy.engine", "httpx", "httpcore", "requests", "urllib3"):
    logging.getLogger(_logger_name).setLevel(logging.WARNING)
app = FastAPI(title="svc-processos")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(process_router)
app.include_router(process_client_router)
app.include_router(tracked_process_router)
app.include_router(tracked_process_v1_router)
app.include_router(phase_router)
app.include_router(debug_router)


@app.on_event("startup")
def startup_event():
    try:
        Base.metadata.create_all(engine)
    except Exception as exc:
        logging.error("[svc-processos] database initialization failed type=%s", type(exc).__name__)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "svc-processos"}
