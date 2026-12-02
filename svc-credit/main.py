import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.kea_credits_routes import router as credit_router

app = FastAPI(title="svc-credit")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(credit_router)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "svc-credit"}
