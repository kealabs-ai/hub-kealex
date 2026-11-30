import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.contract_routes import router

app = FastAPI(title="svc-contratos", version="1.0.0")
origins = [value.strip() for value in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if value.strip()]
if "*" in origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key"])
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-contratos"}
