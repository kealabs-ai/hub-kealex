from datetime import datetime

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, String

from app.infrastructure.database.models.auth_models import Base


class UserSession(Base):
    """Sessão autenticada. Guarda apenas o hash SHA-256 dos refresh tokens, nunca o valor bruto."""

    __tablename__ = "user_sessions"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False, index=True)
    tenant_id = Column(String(36), nullable=False, index=True)
    refresh_token_hash = Column(String(64), nullable=False, index=True)
    previous_token_hash = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    last_activity_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    remember_me = Column(Boolean, nullable=False, default=False)
    ip = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    rotated_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    revoked_reason = Column(String(32), nullable=True)


class AuthAuditLog(Base):
    """Auditoria de eventos de autenticação. Nunca grava tokens, senhas ou valores de cookie."""

    __tablename__ = "auth_audit_log"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(String(36), nullable=True, index=True)
    tenant_id = Column(String(36), nullable=True, index=True)
    session_id = Column(String(36), nullable=True, index=True)
    event = Column(String(32), nullable=False)
    ip = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
