import os
from dataclasses import dataclass


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as error:
        raise RuntimeError(f"{name} deve ser um inteiro positivo") from error
    if value <= 0:
        raise RuntimeError(f"{name} deve ser um inteiro positivo")
    return value


def _boolean(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    normalized = raw.strip().lower()
    if normalized in ("true", "1", "yes", "on"):
        return True
    if normalized in ("false", "0", "no", "off"):
        return False
    raise RuntimeError(f"{name} deve ser true ou false")


@dataclass(frozen=True)
class SessionSettings:
    idle_timeout_min: int
    idle_timeout_admin_min: int
    warning_before_min: int
    activity_ping_min: int
    remember_me_enabled: bool
    remember_me_days: int
    reauth_valid_min: int
    cleanup_retention_days: int
    login_rate_limit_per_min: int = 5
    # Aceita, uma vez, o refresh token JWT emitido antes da troca de sessões. Desligar após ~30 dias do deploy.
    legacy_refresh_enabled: bool = True


def load_session_settings() -> SessionSettings:
    """Lê as regras de sessão do ambiente. Valores inválidos falham ao iniciar (fail closed)."""
    return SessionSettings(
        idle_timeout_min=_positive_int("SESSION_IDLE_TIMEOUT_MIN", 30),
        idle_timeout_admin_min=_positive_int("SESSION_IDLE_TIMEOUT_ADMIN_MIN", 15),
        warning_before_min=_positive_int("SESSION_WARNING_BEFORE_MIN", 2),
        activity_ping_min=_positive_int("SESSION_ACTIVITY_PING_MIN", 5),
        remember_me_enabled=_boolean("SESSION_REMEMBER_ME_ENABLED", True),
        remember_me_days=_positive_int("SESSION_REMEMBER_ME_DAYS", 30),
        reauth_valid_min=_positive_int("SESSION_REAUTH_VALID_MIN", 5),
        cleanup_retention_days=_positive_int("SESSION_CLEANUP_RETENTION_DAYS", 90),
        login_rate_limit_per_min=_positive_int("AUTH_LOGIN_RATE_LIMIT_PER_MIN", 5),
        legacy_refresh_enabled=_boolean("SESSION_LEGACY_REFRESH_ENABLED", True),
    )
