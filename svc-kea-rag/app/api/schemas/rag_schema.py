from typing import Optional

from pydantic import BaseModel, Field

from app.domain.limits import (
    DEFAULT_RESULTS,
    MAX_CONTENT_CHARS,
    MAX_QUERY_CHARS,
    MAX_RESULTS,
    MAX_SCOPE_DOCUMENTS,
    MAX_TITLE_CHARS,
)


class DocumentoIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=MAX_TITLE_CHARS)
    conteudo: str = Field(min_length=1, max_length=MAX_CONTENT_CHARS)
    processoId: Optional[str] = None


class BuscaIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=MAX_QUERY_CHARS)
    processoId: Optional[str] = None
    # Quando informado, a busca fica restrita a estes documentos (dentro do escopo do solicitante).
    documentoIds: Optional[list[str]] = Field(default=None, max_length=MAX_SCOPE_DOCUMENTS)
    limite: int = Field(default=DEFAULT_RESULTS, ge=1, le=MAX_RESULTS)
