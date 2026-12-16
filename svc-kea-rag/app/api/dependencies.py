from functools import lru_cache

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import (
    ALGORITHM,
    KEALEX_SECRET_KEY,
    WEAVIATE_API_KEY,
    WEAVIATE_GRPC_HOST,
    WEAVIATE_GRPC_PORT,
    WEAVIATE_HTTP_HOST,
    WEAVIATE_HTTP_PORT,
    WEAVIATE_SECURE,
    WEAVIATE_TIMEOUT_SECONDS,
)
from app.domain.vector_store import VectorStore
from app.infrastructure.database.session import get_db
from app.infrastructure.embeddings.openai_embeddings import embed_texts
from app.infrastructure.security.tenant_access import enforce_active_tenant
from app.infrastructure.vector.weaviate_store import WeaviateVectorStore

bearer = HTTPBearer()


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(creds.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("pre") is True:
            raise HTTPException(403, "Token temporario restrito ao faturamento")
        if not payload.get("tenant_id") or not payload.get("sub"):
            raise HTTPException(401, "Token missing tenant/user")
        return enforce_active_tenant(payload, db)
    except JWTError:
        raise HTTPException(401, "Token invalido")


def get_embedder():
    """Ponto de injeção do provedor de embeddings; testes substituem esta dependência."""
    return embed_texts


@lru_cache(maxsize=1)
def _shared_vector_store() -> WeaviateVectorStore:
    """Uma conexão gRPC por processo. Falha de configuração ou de conexão lança VectorStoreUnavailable (503)."""
    return WeaviateVectorStore.connect(
        http_host=WEAVIATE_HTTP_HOST,
        http_port=WEAVIATE_HTTP_PORT,
        grpc_host=WEAVIATE_GRPC_HOST,
        grpc_port=WEAVIATE_GRPC_PORT,
        api_key=WEAVIATE_API_KEY,
        secure=WEAVIATE_SECURE,
        timeout_seconds=WEAVIATE_TIMEOUT_SECONDS,
    )


def get_vector_store() -> VectorStore:
    """Ponto de injeção do Weaviate; testes substituem esta dependência por um fake."""
    return _shared_vector_store()
