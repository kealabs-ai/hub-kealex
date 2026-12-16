import hashlib
import logging
import time
import uuid
from typing import Callable, Optional

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Query, Session

from app.application.use_cases.chunking import split_into_chunks
from app.application.use_cases.process_scope import ensure_processo_in_scope
from app.core.config import RAG_CHUNK_MAX_CHARS, RAG_CHUNK_OVERLAP_CHARS
from app.domain.limits import MAX_SCOPE_DOCUMENTS
from app.domain.vector_store import ChunkRecord, VectorStore, VectorStoreUnavailable
from app.infrastructure.database.models import RagDocumento
from app.infrastructure.embeddings.openai_embeddings import EmbeddingUnavailable

logger = logging.getLogger(__name__)

Embedder = Callable[[list[str]], list[list[float]]]
TEXT_MIME_TYPE = "text/plain"


def _require_document_role(payload: dict) -> None:
    if payload.get("role") not in ("admin", "advogado"):
        raise HTTPException(403, "Acesso negado")


def _scoped_documents(db: Session, payload: dict) -> Query:
    """Documentos do tenant. Advogado vê apenas os que enviou; admin vê o tenant inteiro."""
    query = db.query(RagDocumento).filter(RagDocumento.tenant_id == payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.filter(RagDocumento.owner_user_id == payload.get("sub"))
    return query


def _scoped_query(db: Session, payload: dict, processo_id: Optional[str]) -> Query:
    query = _scoped_documents(db, payload)
    if processo_id:
        query = query.filter(RagDocumento.processo_id == processo_id)
    return query


def _embed_or_502(embedder: Embedder, texts: list[str]) -> list[list[float]]:
    try:
        vectors = embedder(texts)
    except EmbeddingUnavailable as exc:
        raise HTTPException(502, str(exc)) from exc
    if len(vectors) != len(texts):
        raise HTTPException(502, "Resposta incompleta do provedor de embeddings.")
    return vectors


def _log_stage(stage: str, tenant_id: Optional[str], file_id: Optional[str], started: float) -> None:
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    logger.info("rag.stage name=%s tenant_id=%s file_id=%s elapsed_ms=%d", stage, tenant_id, file_id or "-", elapsed_ms)


def _discard_vectors(vector_store: VectorStore, tenant_id: str, file_id: str) -> None:
    """Compensação: remove trechos órfãos quando o registro no MySQL não foi gravado."""
    try:
        vector_store.delete_file_chunks(tenant_id, file_id)
    except VectorStoreUnavailable:
        logger.error("rag.vector_compensation_failed tenant_id=%s file_id=%s", tenant_id, file_id)


def index_document(
    db: Session,
    payload: dict,
    vector_store: VectorStore,
    titulo: str,
    conteudo: str,
    processo_id: Optional[str],
    embedder: Embedder,
    model_name: str,
) -> RagDocumento:
    """Ordem de escrita: vetores no Weaviate, depois o registro no MySQL. Se o MySQL falhar, os vetores são removidos."""
    _require_document_role(payload)
    tenant_id = payload.get("tenant_id")
    if processo_id:
        ensure_processo_in_scope(db, processo_id, payload)

    chunks = split_into_chunks(conteudo, RAG_CHUNK_MAX_CHARS, RAG_CHUNK_OVERLAP_CHARS)
    if not chunks:
        raise HTTPException(422, "O conteúdo não possui texto indexável.")

    file_id = str(uuid.uuid4())
    # Embeddings são calculados antes de qualquer escrita: nenhuma transação fica aberta durante a chamada externa.
    started = time.perf_counter()
    vectors = _embed_or_502(embedder, chunks)
    _log_stage("embed", tenant_id, file_id, started)

    records = [
        ChunkRecord(
            file_id=file_id,
            chunk_index=position,
            content=chunk,
            title=titulo,
            mime_type=TEXT_MIME_TYPE,
            vector=vector,
        )
        for position, (chunk, vector) in enumerate(zip(chunks, vectors))
    ]
    started = time.perf_counter()
    vector_store.add_chunks(tenant_id, records)
    _log_stage("vector_write", tenant_id, file_id, started)

    documento = RagDocumento(
        id=file_id,
        tenant_id=tenant_id,
        owner_user_id=payload.get("sub"),
        processo_id=processo_id,
        titulo=titulo,
        content_sha256=hashlib.sha256(conteudo.encode("utf-8")).hexdigest(),
        chunk_count=len(chunks),
        modelo_embedding=model_name,
    )
    started = time.perf_counter()
    try:
        db.add(documento)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        _discard_vectors(vector_store, tenant_id, file_id)
        logger.error("rag.document_index_failed type=%s tenant_id=%s file_id=%s", type(exc).__name__, tenant_id, file_id)
        raise HTTPException(503, "Não foi possível salvar o documento. Tente novamente.") from exc
    _log_stage("metadata_commit", tenant_id, file_id, started)
    logger.info("rag.document_indexed chunks=%d tenant_id=%s file_id=%s", len(chunks), tenant_id, file_id)
    return documento


def list_documents(db: Session, payload: dict, processo_id: Optional[str], limit: int) -> list[RagDocumento]:
    _require_document_role(payload)
    return _scoped_query(db, payload, processo_id).order_by(RagDocumento.created_at.desc()).limit(limit).all()


def delete_document(db: Session, payload: dict, vector_store: VectorStore, documento_id: str) -> None:
    """Remove os vetores antes do registro. Se o MySQL falhar depois, repetir a remoção é seguro."""
    _require_document_role(payload)
    tenant_id = payload.get("tenant_id")
    documento = _scoped_documents(db, payload).filter(RagDocumento.id == documento_id).first()
    if documento is None:
        raise HTTPException(404, "Documento nao encontrado")

    started = time.perf_counter()
    vector_store.delete_file_chunks(tenant_id, documento.id)
    _log_stage("vector_delete", tenant_id, documento.id, started)
    try:
        db.delete(documento)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("rag.document_delete_failed type=%s tenant_id=%s file_id=%s", type(exc).__name__, tenant_id, documento.id)
        raise HTTPException(503, "Não foi possível remover o documento. Tente novamente.") from exc


def search_chunks(
    db: Session,
    payload: dict,
    vector_store: VectorStore,
    pergunta: str,
    processo_id: Optional[str],
    limit: int,
    embedder: Embedder,
    alpha: float,
    documento_ids: Optional[list[str]] = None,
) -> list[dict]:
    """O escopo sai do MySQL; o Weaviate só recebe os file_ids autorizados e o tenant do solicitante."""
    _require_document_role(payload)
    tenant_id = payload.get("tenant_id")
    if processo_id:
        ensure_processo_in_scope(db, processo_id, payload)

    if documento_ids is not None and not documento_ids:
        # Lista vazia significa "nenhum documento": não consulta o Weaviate.
        return []
    consulta = _scoped_query(db, payload, processo_id)
    if documento_ids is not None:
        consulta = consulta.filter(RagDocumento.id.in_(documento_ids))
    documentos = consulta.order_by(RagDocumento.created_at.desc()).limit(MAX_SCOPE_DOCUMENTS).all()
    if not documentos:
        logger.info("rag.search_completed results=0 tenant_id=%s", tenant_id)
        return []
    titulos = {documento.id: documento.titulo for documento in documentos}

    [query_vector] = _embed_or_502(embedder, [pergunta])
    started = time.perf_counter()
    hits = vector_store.hybrid_search(tenant_id, pergunta, query_vector, list(titulos), alpha, limit)
    _log_stage("vector_search", tenant_id, None, started)

    # Citação: nome do documento vem do MySQL, pelo file_id. Trechos sem registro correspondente são descartados.
    resultados = [
        {
            "documentoId": hit.file_id,
            "documentoTitulo": titulos[hit.file_id],
            "ordem": hit.chunk_index,
            "conteudo": hit.content,
            "score": round(hit.score, 4),
        }
        for hit in hits
        if hit.file_id in titulos
    ]
    logger.info("rag.search_completed results=%d tenant_id=%s", len(resultados), tenant_id)
    return resultados
