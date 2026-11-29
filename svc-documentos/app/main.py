import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.document_routes import router as document_router
from app.api.routes.document_analysis_routes import router as document_analysis_router
from app.api.routes.google_drive_integration_routes import router as google_drive_integration_router
from app.infrastructure.database.models.document_model import Base
from app.infrastructure.database.models import analysis_model as _analysis_models
from app.infrastructure.database.session import engine

app = FastAPI(title="svc-documentos")
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def prevent_document_metadata_caching(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if any(
        path == base or path.startswith(base + "/")
        for base in (
            "/v1/lex/documentos",
            "/k1/lex/documentos",
            "/k1/lex/analise-documentos",
            "/api/v1/integrations/google",
        )
    ):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Pragma"] = "no-cache"
    return response


app.include_router(document_router)
app.include_router(document_analysis_router)
app.include_router(google_drive_integration_router)


@app.on_event("startup")
def startup_event():
    Base.metadata.create_all(engine)


@app.get("/health")
def health():
    return {"status": "ok", "service": "svc-documentos"}
