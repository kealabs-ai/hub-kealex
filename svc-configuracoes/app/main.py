import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.agent_routes import router as agent_router
from app.api.routes.configuration_routes import router as configuration_router
from app.api.routes.drive_routes import router as drive_router
from app.infrastructure.database.models.configuration_model import Base
from app.infrastructure.database.session import engine
app = FastAPI(title="svc-configuracoes")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(configuration_router)
app.include_router(agent_router)
app.include_router(drive_router)
@app.on_event("startup")
def startup_event():
    Base.metadata.create_all(engine)
@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-configuracoes"}
