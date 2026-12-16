import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.dependencies import get_vector_store
from app.api.routes.document_routes import router as document_router
from app.api.routes.search_routes import router as search_router
from app.domain.vector_store import VectorStoreUnavailable

logging.basicConfig(
    level=logging.DEBUG if os.getenv("KEALEX_DEBUG", "false").lower() == "true" else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
for _logger_name in ("sqlalchemy.engine", "httpx", "httpcore", "requests", "urllib3"):
    logging.getLogger(_logger_name).setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


def _check_vector_store_at_startup() -> None:
    """Só registra o estado: o serviço sobe mesmo sem Weaviate, e as rotas de documentos respondem 503."""
    try:
        store = get_vector_store()
    except VectorStoreUnavailable:
        logger.error(
            "rag.weaviate_unavailable_at_startup: confira KEALEX_WEAVIATE_HTTP_HOST, KEALEX_WEAVIATE_GRPC_PORT, "
            "KEALEX_WEAVIATE_API_KEY e a conectividade interna com o Weaviate"
        )
        return
    if store.is_ready():
        logger.info("rag.weaviate_ready")
    else:
        logger.error("rag.weaviate_not_ready: /v1/.well-known/ready não respondeu; verifique o host interno e a porta HTTP")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _check_vector_store_at_startup()
    yield


app = FastAPI(title="svc-kea-rag", lifespan=lifespan)
cors_allowed_origins = [origin.strip() for origin in os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if "*" in cors_allowed_origins:
    raise RuntimeError("KEALEX_CORS_ALLOWED_ORIGINS must list explicit origins; wildcard is forbidden")
app.add_middleware(CORSMiddleware, allow_origins=cors_allowed_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(document_router)
app.include_router(search_router)


@app.exception_handler(VectorStoreUnavailable)
async def _vector_store_unavailable(_request, exc: VectorStoreUnavailable):
    # A mensagem é sempre segura para o cliente (sem corpo de resposta do Weaviate).
    return JSONResponse(status_code=503, content={"detail": str(exc)})


# Sem create_all no startup: o schema é versionado em migrations/ e aplicado antes do deploy.


@app.get("/health")
def health():
    return {"status": "healthy", "service": "svc-kea-rag"}
