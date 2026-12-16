import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """Timestamp UTC sem tzinfo, compatível com colunas DATETIME do MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RagDocumento(Base):
    """Documento indexado. O `id` é o `file_id` usado como propriedade dos trechos no Weaviate.

    Os trechos e vetores ficam no Weaviate; este registro é a fonte da verdade para escopo e citações.
    """

    __tablename__ = "rag_documentos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False)
    owner_user_id = Column(String(36), nullable=False)
    processo_id = Column(String(36), nullable=True)
    titulo = Column(String(255), nullable=False)
    content_sha256 = Column(String(64), nullable=False)
    chunk_count = Column(Integer, nullable=False, default=0)
    # Modelo de embedding usado nos vetores deste documento. Trocar o modelo exige reindexar.
    modelo_embedding = Column(String(100), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
