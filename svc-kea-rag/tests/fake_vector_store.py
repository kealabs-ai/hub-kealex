"""Armazenamento vetorial falso para testes. Segue as mesmas regras do adaptador Weaviate (tenant e file_id), sem rede."""
import math
from typing import Optional

from app.domain.vector_store import ChunkHit, ChunkRecord, VectorStoreUnavailable

_UNAVAILABLE = "O armazenamento vetorial está indisponível. Tente novamente."


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot / norm if norm else 0.0


class FakeVectorStore:
    def __init__(self, fail_writes: bool = False, fail_search: bool = False):
        self.fail_writes = fail_writes
        self.fail_search = fail_search
        self.tenants: dict[str, dict[str, list[ChunkRecord]]] = {}
        self.search_calls: list[dict] = []
        self.delete_calls: list[tuple[str, str]] = []

    def is_ready(self) -> bool:
        return True

    def add_chunks(self, tenant_id: str, chunks: list[ChunkRecord]) -> None:
        if self.fail_writes:
            raise VectorStoreUnavailable(_UNAVAILABLE)
        bucket = self.tenants.setdefault(tenant_id, {})
        for chunk in chunks:
            bucket.setdefault(chunk.file_id, []).append(chunk)

    def delete_file_chunks(self, tenant_id: str, file_id: str) -> None:
        self.delete_calls.append((tenant_id, file_id))
        self.tenants.get(tenant_id, {}).pop(file_id, None)

    def hybrid_search(
        self,
        tenant_id: str,
        query_text: str,
        query_vector: list[float],
        file_ids: list[str],
        alpha: float,
        limit: int,
    ) -> list[ChunkHit]:
        self.search_calls.append({"tenant_id": tenant_id, "file_ids": list(file_ids), "alpha": alpha, "limit": limit})
        if self.fail_search:
            raise VectorStoreUnavailable(_UNAVAILABLE)
        bucket = self.tenants.get(tenant_id, {})
        hits = [
            ChunkHit(
                file_id=chunk.file_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=_cosine(query_vector, chunk.vector),
            )
            for file_id in file_ids
            for chunk in bucket.get(file_id, [])
        ]
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:limit]

    def chunk_count(self, tenant_id: str, file_id: Optional[str] = None) -> int:
        bucket = self.tenants.get(tenant_id, {})
        if file_id is not None:
            return len(bucket.get(file_id, []))
        return sum(len(chunks) for chunks in bucket.values())
