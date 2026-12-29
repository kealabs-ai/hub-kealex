import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, String, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Atendimento(Base):
    __tablename__ = "atendimentos"
    __table_args__ = (
        Index("ix_atendimentos_tenant_user_horario", "tenant_id", "user_id", "horario"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False)
    user_id = Column(String(36), nullable=False)
    nome = Column(String(120), nullable=False)
    telefone = Column(String(11), nullable=False)
    horario = Column(DateTime, nullable=False)  # armazenado em UTC, sem fuso
    descricao = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
