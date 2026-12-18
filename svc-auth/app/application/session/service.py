from datetime import datetime
from enum import Enum
from uuid import uuid4

from sqlalchemy.orm import Session

from app.application.session.policy import (
    effective_remember_me,
    hash_refresh_token,
    idle_timeout,
    is_idle_expired,
    new_refresh_token,
)
from app.core.session_settings import SessionSettings
from app.infrastructure.database.models.session_models import AuthAuditLog, UserSession

MAX_IP_LENGTH = 45
MAX_USER_AGENT_LENGTH = 255
# Um refresh token já rotacionado, usado de novo dentro desta janela, é corrida entre abas e não reuso.
REFRESH_REUSE_GRACE_SECONDS = 10
# Intervalo mínimo entre sinais de atividade gravados para a mesma sessão.
ACTIVITY_MIN_INTERVAL_SECONDS = 60


class AuditEvent(str, Enum):
    login = "login"
    logout = "logout"
    refresh = "refresh"
    idle_expired = "idle_expired"
    token_reuse = "token_reuse"
    reauth = "reauth"
    login_failed = "login_failed"


def create_session(
    db: Session,
    *,
    user_id: str,
    tenant_id: str,
    role,
    remember_me_requested: bool,
    ip: str | None,
    user_agent: str | None,
    settings: SessionSettings,
    now: datetime,
) -> tuple[UserSession, str]:
    """Cria uma sessão nova (session_id novo a cada login) e devolve o refresh token bruto uma única vez.

    O chamador faz o commit. Só o hash do refresh token é persistido.
    """
    raw_token = new_refresh_token()
    session = UserSession(
        id=str(uuid4()),
        user_id=user_id,
        tenant_id=tenant_id,
        refresh_token_hash=hash_refresh_token(raw_token),
        previous_token_hash=None,
        created_at=now,
        last_activity_at=now,
        remember_me=effective_remember_me(role, remember_me_requested, settings),
        ip=_truncate(ip, MAX_IP_LENGTH),
        user_agent=_truncate(user_agent, MAX_USER_AGENT_LENGTH),
        rotated_at=None,
        revoked_at=None,
        revoked_reason=None,
    )
    db.add(session)
    db.flush()
    return session, raw_token


def lookup_refresh_token(db: Session, raw_token: str) -> tuple[UserSession | None, bool]:
    """Acha a sessão pelo refresh token. Devolve (sessão, é_reuso): reuso = token anterior já rotacionado."""
    digest = hash_refresh_token(raw_token)
    session = db.query(UserSession).filter(UserSession.refresh_token_hash == digest).first()
    if session is not None:
        return session, False
    previous = db.query(UserSession).filter(UserSession.previous_token_hash == digest).first()
    return previous, previous is not None


def rotate_refresh_token(session: UserSession, now: datetime) -> str:
    """Gera novo refresh token e invalida o anterior. Não altera last_activity_at: refresh não é atividade."""
    raw_token = new_refresh_token()
    session.previous_token_hash = session.refresh_token_hash
    session.refresh_token_hash = hash_refresh_token(raw_token)
    session.rotated_at = now
    return raw_token


def is_within_reuse_grace(session: UserSession, now: datetime) -> bool:
    if session.rotated_at is None:
        return False
    return (now - session.rotated_at).total_seconds() <= REFRESH_REUSE_GRACE_SECONDS


def revoke_session(db: Session, session: UserSession, *, reason: str, now: datetime) -> None:
    """Revoga a sessão uma única vez. Uma revogação já feita não é sobrescrita."""
    if session.revoked_at is None:
        session.revoked_at = now
        session.revoked_reason = reason[:32]
        db.flush()


def expire_if_idle(db: Session, session: UserSession, *, role, settings: SessionSettings, now: datetime) -> bool:
    """Revoga a sessão por ociosidade quando o limite do perfil foi ultrapassado. Retorna True se expirou."""
    timeout = idle_timeout(role, session.remember_me, settings)
    if not is_idle_expired(session.last_activity_at, now, timeout):
        return False
    revoke_session(db, session, reason="idle_expired", now=now)
    record_audit(
        db,
        event=AuditEvent.idle_expired,
        user_id=session.user_id,
        tenant_id=session.tenant_id,
        session_id=session.id,
        ip=session.ip,
        user_agent=session.user_agent,
        now=now,
    )
    return True


def record_audit(
    db: Session,
    *,
    event: AuditEvent,
    user_id: str | None,
    tenant_id: str | None,
    session_id: str | None,
    ip: str | None,
    user_agent: str | None,
    now: datetime,
) -> AuthAuditLog:
    entry = AuthAuditLog(
        user_id=user_id,
        tenant_id=tenant_id,
        session_id=session_id,
        event=AuditEvent(event).value,
        ip=_truncate(ip, MAX_IP_LENGTH),
        user_agent=_truncate(user_agent, MAX_USER_AGENT_LENGTH),
        created_at=now,
    )
    db.add(entry)
    db.flush()
    return entry


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]
