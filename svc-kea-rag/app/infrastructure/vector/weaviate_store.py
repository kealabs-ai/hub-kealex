"""Adaptador do Weaviate (cliente v4, gRPC para consultas e lotes).

- Uma collection (KeaDocumentChunk) com multi-tenancy: cada tenant do MySQL é um tenant do Weaviate com o mesmo nome.
- Propriedades: content, file_id (identificador exato do documento no MySQL), chunk_index, title e mime_type.
- Os vetores são calculados pelo serviço (vectorizer none); o Weaviate não chama provedor de embeddings.
- Nunca registra conteúdo de trechos nem corpos de resposta do Weaviate.
"""
import logging
import uuid
from typing import Any

import weaviate
from weaviate.classes.config import Configure, DataType, Property, Tokenization
from weaviate.classes.data import DataObject
from weaviate.classes.init import Auth, AdditionalConfig, Timeout
from weaviate.classes.query import Filter, MetadataQuery
from weaviate.exceptions import WeaviateBaseError

from app.domain.vector_store import ChunkHit, ChunkRecord, VectorStoreUnavailable

logger = logging.getLogger(__name__)

COLLECTION_NAME = "KeaDocumentChunk"
_UNAVAILABLE_MESSAGE = "O armazenamento vetorial está indisponível. Tente novamente."
_CONNECT_TIMEOUT_SECONDS = 5


def chunk_uuid(file_id: str, chunk_index: int) -> str:
    """UUID determinístico do trecho: reindexar o mesmo arquivo nunca cria duplicatas."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"kea-rag:{file_id}:{chunk_index}"))


class WeaviateVectorStore:
    def __init__(self, client: Any, timeout_seconds: float = 30):
        self._client = client
        self._timeout_seconds = timeout_seconds
        self._collection_ready = False

    @classmethod
    def connect(
        cls,
        *,
        http_host: str,
        http_port: int,
        grpc_host: str,
        grpc_port: int,
        api_key: str,
        secure: bool,
        timeout_seconds: float,
    ) -> "WeaviateVectorStore":
        if not http_host or not api_key:
            raise VectorStoreUnavailable("O armazenamento vetorial não está configurado.")
        try:
            client = weaviate.connect_to_custom(
                http_host=http_host,
                http_port=http_port,
                http_secure=secure,
                grpc_host=grpc_host,
                grpc_port=grpc_port,
                grpc_secure=secure,
                auth_credentials=Auth.api_key(api_key),
                additional_config=AdditionalConfig(
                    timeout=Timeout(init=_CONNECT_TIMEOUT_SECONDS, query=timeout_seconds, insert=timeout_seconds),
                ),
                skip_init_checks=True,
            )
        except (WeaviateBaseError, OSError) as exc:
            logger.error("rag.weaviate_connect_failed type=%s", type(exc).__name__)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc
        return cls(client, timeout_seconds=timeout_seconds)

    def close(self) -> None:
        self._client.close()

    def is_ready(self) -> bool:
        """Consulta /v1/.well-known/ready do Weaviate. Falha de rede conta como não pronto."""
        try:
            return bool(self._client.is_ready())
        except (WeaviateBaseError, OSError):
            return False

    def add_chunks(self, tenant_id: str, chunks: list[ChunkRecord]) -> None:
        if not chunks:
            return
        collection = self._tenant_collection(tenant_id)
        objects = [
            DataObject(
                uuid=chunk_uuid(chunk.file_id, chunk.chunk_index),
                properties={
                    "content": chunk.content,
                    "file_id": chunk.file_id,
                    "chunk_index": chunk.chunk_index,
                    "title": chunk.title,
                    "mime_type": chunk.mime_type,
                },
                vector=chunk.vector,
            )
            for chunk in chunks
        ]
        file_id = chunks[0].file_id
        try:
            result = collection.data.insert_many(objects)
        except (WeaviateBaseError, OSError) as exc:
            self._discard_partial_write(tenant_id, file_id)
            logger.error("rag.weaviate_insert_failed type=%s tenant_id=%s file_id=%s", type(exc).__name__, tenant_id, file_id)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc
        if result.has_errors:
            self._discard_partial_write(tenant_id, file_id)
            logger.error("rag.weaviate_insert_rejected tenant_id=%s file_id=%s", tenant_id, file_id)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE)

    def delete_file_chunks(self, tenant_id: str, file_id: str) -> None:
        """Remove todos os trechos do arquivo. Idempotente: sem tenant ou sem trechos, não faz nada."""
        try:
            if not self._client.collections.exists(COLLECTION_NAME):
                return
            collection = self._client.collections.get(COLLECTION_NAME)
            if not collection.tenants.exists(tenant_id):
                return
            collection.with_tenant(tenant_id).data.delete_many(
                where=Filter.by_property("file_id").equal(file_id),
            )
        except (WeaviateBaseError, OSError) as exc:
            logger.error("rag.weaviate_delete_failed type=%s tenant_id=%s file_id=%s", type(exc).__name__, tenant_id, file_id)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc

    def hybrid_search(
        self,
        tenant_id: str,
        query_text: str,
        query_vector: list[float],
        file_ids: list[str],
        alpha: float,
        limit: int,
    ) -> list[ChunkHit]:
        """Busca híbrida (BM25 + vetorial) somente no tenant e somente nos arquivos informados."""
        if not file_ids:
            return []
        collection = self._tenant_collection(tenant_id)
        try:
            response = collection.query.hybrid(
                query=query_text,
                vector=query_vector,
                alpha=alpha,
                limit=limit,
                filters=Filter.by_property("file_id").contains_any(file_ids),
                return_metadata=MetadataQuery(score=True),
                return_properties=["content", "file_id", "chunk_index"],
            )
        except (WeaviateBaseError, OSError) as exc:
            logger.error("rag.weaviate_search_failed type=%s tenant_id=%s", type(exc).__name__, tenant_id)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc
        return [
            ChunkHit(
                file_id=str(obj.properties["file_id"]),
                chunk_index=int(obj.properties["chunk_index"]),
                content=str(obj.properties["content"]),
                score=float(obj.metadata.score or 0.0),
            )
            for obj in response.objects
        ]

    def _ensure_collection(self) -> None:
        if self._collection_ready:
            return
        try:
            if not self._client.collections.exists(COLLECTION_NAME):
                self._client.collections.create(
                    COLLECTION_NAME,
                    multi_tenancy_config=Configure.multi_tenancy(enabled=True, auto_tenant_creation=False),
                    vectorizer_config=Configure.Vectorizer.none(),
                    properties=[
                        Property(name="content", data_type=DataType.TEXT),
                        # FIELD: correspondência exata do identificador, sem quebrar o UUID em palavras.
                        Property(name="file_id", data_type=DataType.TEXT, tokenization=Tokenization.FIELD),
                        Property(name="chunk_index", data_type=DataType.INT),
                        Property(name="title", data_type=DataType.TEXT),
                        Property(name="mime_type", data_type=DataType.TEXT, tokenization=Tokenization.FIELD),
                    ],
                )
        except (WeaviateBaseError, OSError) as exc:
            logger.error("rag.weaviate_collection_failed type=%s", type(exc).__name__)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc
        self._collection_ready = True

    def _tenant_collection(self, tenant_id: str):
        """Collection apontando para o tenant, criando o tenant no Weaviate se ainda não existir."""
        self._ensure_collection()
        try:
            collection = self._client.collections.get(COLLECTION_NAME)
            if not collection.tenants.exists(tenant_id):
                collection.tenants.create(tenant_id)
            return collection.with_tenant(tenant_id)
        except (WeaviateBaseError, OSError) as exc:
            logger.error("rag.weaviate_tenant_failed type=%s tenant_id=%s", type(exc).__name__, tenant_id)
            raise VectorStoreUnavailable(_UNAVAILABLE_MESSAGE) from exc

    def _discard_partial_write(self, tenant_id: str, file_id: str) -> None:
        """Compensação: remove trechos já gravados de uma escrita que falhou. Falha aqui só é registrada."""
        try:
            self.delete_file_chunks(tenant_id, file_id)
        except VectorStoreUnavailable:
            logger.error("rag.weaviate_compensation_failed tenant_id=%s file_id=%s", tenant_id, file_id)
