from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_embedder, get_vector_store, verify_token
from app.api.schemas.rag_schema import DocumentoIn
from app.application.use_cases.document_service import delete_document, index_document, list_documents
from app.domain.limits import DEFAULT_LIST_LIMIT, MAX_LIST_LIMIT
from app.infrastructure.database.models import RagDocumento
from app.infrastructure.database.session import get_db
from app.infrastructure.embeddings.openai_embeddings import embedding_model_name

router = APIRouter()


def _documento_to_dict(documento: RagDocumento) -> dict:
    return {
        "id": documento.id,
        "titulo": documento.titulo,
        "processoId": documento.processo_id,
        "chunkCount": documento.chunk_count,
        "createdAt": documento.created_at.isoformat() if documento.created_at else None,
    }


@router.post("/v1/lex/rag/documentos", status_code=201)
@router.post("/k1/lex/rag/documentos", status_code=201)
def indexar_documento(
    body: DocumentoIn,
    db: Session = Depends(get_db),
    payload=Depends(verify_token),
    embedder=Depends(get_embedder),
    vector_store=Depends(get_vector_store),
):
    documento = index_document(
        db,
        payload,
        vector_store=vector_store,
        titulo=body.titulo.strip(),
        conteudo=body.conteudo,
        processo_id=body.processoId,
        embedder=embedder,
        model_name=embedding_model_name(),
    )
    return _documento_to_dict(documento)


@router.get("/v1/lex/rag/documentos")
@router.get("/k1/lex/rag/documentos")
def listar_documentos(
    processoId: Optional[str] = None,
    limite: int = Query(default=DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    db: Session = Depends(get_db),
    payload=Depends(verify_token),
):
    return [_documento_to_dict(doc) for doc in list_documents(db, payload, processoId, limite)]


@router.delete("/v1/lex/rag/documentos/{documento_id}", status_code=204)
@router.delete("/k1/lex/rag/documentos/{documento_id}", status_code=204)
def remover_documento(
    documento_id: str,
    db: Session = Depends(get_db),
    payload=Depends(verify_token),
    vector_store=Depends(get_vector_store),
):
    delete_document(db, payload, vector_store, documento_id)
