import os
from datetime import timedelta

from app.core.config import KEALEX_SECRET_KEY
from app.shared_auth.tokens import TokenConfig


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


def load_token_config() -> TokenConfig:
    """Configuração de emissão/validação de access token. Valores inválidos falham ao iniciar."""
    # O algoritmo é sempre HS256. JWT_ALGORITHM não é lida: um valor diferente (ex.: RS256 de um
    # modelo de configuração) não pode quebrar a emissão do token no login.
    return TokenConfig(
        secret=KEALEX_SECRET_KEY,
        issuer=(os.getenv("JWT_ISSUER") or "svc-auth").strip(),
        # Sem audience: o token não carrega `aud` (ver shared/kealex_auth). JWT_AUDIENCE não é lida.
        audience=None,
        access_ttl=timedelta(minutes=_positive_int("JWT_ACCESS_TTL_MIN", 15)),
        algorithm="HS256",
    )
