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
    algorithm = (os.getenv("JWT_ALGORITHM") or "HS256").strip()
    if algorithm != "HS256":
        # RS256 exige par de chaves distribuído a todos os serviços; fica para etapa posterior.
        raise RuntimeError("JWT_ALGORITHM deve ser HS256 nesta versão")
    return TokenConfig(
        secret=KEALEX_SECRET_KEY,
        issuer=(os.getenv("JWT_ISSUER") or "svc-auth").strip(),
        audience=(os.getenv("JWT_AUDIENCE") or "kealex").strip(),
        access_ttl=timedelta(minutes=_positive_int("JWT_ACCESS_TTL_MIN", 15)),
        algorithm=algorithm,
    )
