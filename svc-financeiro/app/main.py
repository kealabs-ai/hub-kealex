import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.financial_routes import router as financial_router
from app.infrastructure.database.models.honorario_model import Base
from app.infrastructure.database.session import engine

app = FastAPI(title="svc-financeiro")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(financial_router)


@app.on_event("startup")
def startup_event():
    Base.metadata.create_all(engine)


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-financeiro"}
