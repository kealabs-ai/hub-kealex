"""Contrato do armazenamento vetorial. O MySQL é a fonte da verdade; este contrato só guarda trechos e vetores."""
from dataclasses import dataclass
from typing import Protocol


class VectorStoreUnavailable(RuntimeError):
    """Falha do armazenamento vetorial. A mensagem é segura para o cliente: nunca contém corpo de resposta do Weaviate."""


@dataclass(frozen=True)
class ChunkRecord:
    file_id: str
    chunk_index: int
    content: str
    title: str
    mime_type: str
    vector: list[float]


@dataclass(frozen=True)
class ChunkHit:
    file_id: str
    chunk_index: int
    content: str
    score: float


class VectorStore(Protocol):
    def is_ready(self) -> bool: ...

    def add_chunks(self, tenant_id: str, chunks: list[ChunkRecord]) -> None: ...

    def delete_file_chunks(self, tenant_id: str, file_id: str) -> None: ...

    def hybrid_search(
        self,
        tenant_id: str,
        query_text: str,
        query_vector: list[float],
        file_ids: list[str],
        alpha: float,
        limit: int,
    ) -> list[ChunkHit]: ...
