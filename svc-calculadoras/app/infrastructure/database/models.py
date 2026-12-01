import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CalculationMemory(Base):
    __tablename__ = "memorias_calculo"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    process_id: Mapped[str | None] = mapped_column(String(36))
    client_id: Mapped[str | None] = mapped_column(String(36))
    parameter_set_id: Mapped[str | None] = mapped_column(ForeignKey("tabelas_parametros_calculo.id"))
    calculator_type: Mapped[str] = mapped_column(String(40), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    input_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    parameter_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    result_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    result_cents: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (Index("ix_memorias_calculo_tenant_data", "tenant_id", "created_at"),
                      Index("ix_memorias_calculo_tenant_processo", "tenant_id", "process_id"))


class CalculationParameterSet(Base):
    __tablename__ = "tabelas_parametros_calculo"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    calculator_type: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_from: Mapped[str] = mapped_column(String(10), nullable=False)
    valid_until: Mapped[str | None] = mapped_column(String(10))
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False)
    source_description: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("tenant_id", "name", "calculator_type", "version", name="uq_tabelas_parametros_versao"),
                      Index("ix_tabelas_parametros_tenant_tipo_vigencia", "tenant_id", "calculator_type", "valid_from"))


class CalculationOutboxEvent(Base):
    __tablename__ = "eventos_outbox_calculo"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    memory_id: Mapped[str] = mapped_column(ForeignKey("memorias_calculo.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key", name="uq_eventos_outbox_calculo_idempotencia"),
                      Index("ix_eventos_outbox_calculo_pendentes", "published_at", "created_at"))
