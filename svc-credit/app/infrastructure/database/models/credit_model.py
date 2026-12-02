import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(String(36), primary_key=True)
    ativo = Column(Integer, nullable=True)
    asaas_customer_id = Column(String(80), nullable=True)


class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(String(36), primary_key=True)


class KeaCreditsWallet(Base):
    __tablename__ = "carteiras_keacreditos"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organizacao_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True)
    saldo_creditos = Column(Integer, nullable=False, default=0)
    criado_em = Column(DateTime, nullable=False, default=datetime.utcnow)
    atualizado_em = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class KeaCreditsTransaction(Base):
    __tablename__ = "transacoes_keacreditos"
    __table_args__ = (
        UniqueConstraint("organizacao_id", "chave_idempotencia", name="uq_transacoes_keacreditos_idempotencia"),
        UniqueConstraint("asaas_pagamento_id", name="uq_transacoes_keacreditos_asaas_pagamento"),
        Index("ix_transacoes_keacreditos_escopo_criado", "organizacao_id", "criado_em"),
        Index("ix_transacoes_keacreditos_status", "organizacao_id", "status"),
    )
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organizacao_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    usuario_id = Column(String(36), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False)
    quantidade_creditos = Column(Integer, nullable=False)
    valor_centavos = Column(Integer, nullable=True)
    saldo_antes = Column(Integer, nullable=True)
    saldo_depois = Column(Integer, nullable=True)
    chave_idempotencia = Column(String(120), nullable=False)
    pacote_id = Column(String(40), nullable=True)
    descricao = Column(String(240), nullable=False)
    asaas_pagamento_id = Column(String(80), nullable=True)
    codigo_qr_pix = Column(Text, nullable=True)
    codigo_copia_cola_pix = Column(Text, nullable=True)
    pix_expira_em = Column(DateTime, nullable=True)
    criado_em = Column(DateTime, nullable=False, default=datetime.utcnow)
    confirmado_em = Column(DateTime, nullable=True)
