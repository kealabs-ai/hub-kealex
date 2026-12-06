from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Intimacao(Base):
    __tablename__ = "intimacoes"
    __table_args__ = (Index("ix_intimacoes_tenant_publicacao", "tenant_id", "data_publicacao"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    processo_id: Mapped[str | None] = mapped_column(String(36))
    processo_numero: Mapped[str | None] = mapped_column(String(50))
    processo_titulo: Mapped[str | None] = mapped_column(String(255))
    diario: Mapped[str] = mapped_column(String(255), nullable=False)
    data_publicacao: Mapped[str] = mapped_column(String(40), nullable=False)
    conteudo: Mapped[str] = mapped_column(Text, nullable=False)
    resumo_ia: Mapped[str | None] = mapped_column(Text)
    prazo_calculado: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="nova")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class ProcessOwnership(Base):
    """Minimal mapping for tenant and lawyer ownership checks on the shared processos table."""

    __tablename__ = "processos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    advogado_id: Mapped[str] = mapped_column(String(36), nullable=False)
