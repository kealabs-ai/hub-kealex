from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_embedder, get_vector_store, verify_token
from app.api.schemas.rag_schema import BuscaIn
from app.application.use_cases.document_service import search_chunks
from app.core.config import RAG_HYBRID_ALPHA
from app.infrastructure.database.session import get_db

router = APIRouter()


@router.post("/v1/lex/rag/busca")
@router.post("/k1/lex/rag/busca")
def buscar_trechos(
    body: BuscaIn,
    db: Session = Depends(get_db),
    payload=Depends(verify_token),
    embedder=Depends(get_embedder),
    vector_store=Depends(get_vector_store),
):
    resultados = search_chunks(
        db,
        payload,
        vector_store=vector_store,
        pergunta=body.pergunta,
        processo_id=body.processoId,
        documento_ids=body.documentoIds,
        limit=body.limite,
        embedder=embedder,
        alpha=RAG_HYBRID_ALPHA,
    )
    return {"resultados": resultados}
