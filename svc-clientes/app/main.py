import os

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.clientes_routes import router as clientes_router
from app.infrastructure.database.models.client_model import Base
from app.infrastructure.database.session import engine

app = FastAPI(title="svc-clientes")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(clientes_router)

def initialize_database():
    try:
        Base.metadata.create_all(engine)
    except Exception as exc:
        logging.error("[svc-clientes] database initialization failed type=%s", type(exc).__name__)


@app.on_event("startup")
def startup_event():
    initialize_database()

@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-clientes"}
