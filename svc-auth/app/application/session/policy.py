import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from app.core.session_settings import SessionSettings


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def same_token_hash(stored_hash: str, candidate_hash: str) -> bool:
    return hmac.compare_digest(stored_hash, candidate_hash)


def _role_value(role) -> str:
    return str(getattr(role, "value", role))


def is_admin(role) -> bool:
    return _role_value(role) == "admin"


def effective_remember_me(role, requested: bool, settings: SessionSettings) -> bool:
    """"Lembrar-me" só vale para usuários comuns e quando habilitado no ambiente."""
    return bool(requested and settings.remember_me_enabled and not is_admin(role))


def idle_timeout(role, remember_me: bool, settings: SessionSettings) -> timedelta:
    if remember_me:
        return timedelta(days=settings.remember_me_days)
    if is_admin(role):
        return timedelta(minutes=settings.idle_timeout_admin_min)
    return timedelta(minutes=settings.idle_timeout_min)


def is_idle_expired(last_activity_at: datetime, now: datetime, timeout: timedelta) -> bool:
    """Expira somente por ociosidade. O tempo desde a criação da sessão não entra no cálculo."""
    return now - last_activity_at > timeout
