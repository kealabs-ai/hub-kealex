from datetime import datetime
from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
class Base(DeclarativeBase):
    pass
class Audiencia(Base):
    __tablename__ = "audiencias"
    __table_args__ = (Index("ix_audiencias_tenant_data_hora", "tenant_id", "data_hora"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    processo_id: Mapped[str | None] = mapped_column(String(36))
    processo_titulo: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    tipo: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    data_hora: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    local: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    juiz: Mapped[str | None] = mapped_column(String(255))
    partes: Mapped[str | None] = mapped_column(Text)
    observacoes: Mapped[str | None] = mapped_column(Text)
    roteiro: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="agendada")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
class ProcessOwnership(Base):
    __tablename__ = "processos"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    advogado_id: Mapped[str] = mapped_column(String(36), nullable=False)


