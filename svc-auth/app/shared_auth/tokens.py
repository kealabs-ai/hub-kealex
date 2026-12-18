"""Emissão e validação de access tokens do Kealex (JWT).

FONTE CANÔNICA. Não editar as cópias em cada serviço (app/shared_auth/tokens.py):
elas são geradas por svc-auth/scripts/sync_shared_auth.py e um teste garante que são idênticas.

Este módulo não lê variáveis de ambiente: a configuração entra por TokenConfig.
Nunca inclua o token em mensagens de erro ou logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

TOKEN_TYPE_ACCESS = "access"
ALLOWED_ALGORITHMS = ("HS256",)
REQUIRED_CLAIMS = ("sub", "tenant_id", "session_id", "role", "token_type", "iat", "exp", "iss")
# Tolerância para diferença de relógio entre instâncias, em segundos.
CLOCK_SKEW_SECONDS = 60


class TokenError(Exception):
    """Token rejeitado. A mensagem é genérica e nunca contém o token."""


class TokenExpiredError(TokenError):
    """Token com exp no passado."""


class TokenInvalidError(TokenError):
    """Assinatura, issuer, audience, algoritmo, tipo ou claims obrigatórias inválidos."""


@dataclass(frozen=True)
class TokenConfig:
    secret: str = field(repr=False)
    issuer: str
    # Audience é opcional. Hoje o token NÃO carrega `aud`: os serviços que validam JWT com
    # python-jose sem informar audience recusam qualquer token que tenha esse claim.
    # Reativar só depois que todos os serviços passarem audience na validação.
    audience: str | None = None
    access_ttl: timedelta = timedelta(minutes=15)
    algorithm: str = "HS256"

    def __post_init__(self) -> None:
        if not self.secret:
            raise ValueError("secret do token não pode ser vazio")
        if not self.issuer:
            raise ValueError("issuer é obrigatório")
        if self.algorithm not in ALLOWED_ALGORITHMS:
            raise ValueError("algoritmo não suportado nesta versão")
        if self.access_ttl <= timedelta(0):
            raise ValueError("access_ttl deve ser positivo")


def _epoch(moment: datetime) -> int:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def issue_access_token(
    config: TokenConfig,
    *,
    user_id: str,
    tenant_id: str,
    role: str,
    session_id: str,
    now: datetime,
    escritorio_id: str | None = None,
) -> str:
    if not user_id or not tenant_id or not session_id or not role:
        raise ValueError("user_id, tenant_id, session_id e role são obrigatórios")
    issued_at = _epoch(now)
    claims = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "escritorio_id": escritorio_id,
        "session_id": session_id,
        "token_type": TOKEN_TYPE_ACCESS,
        "iat": issued_at,
        "exp": issued_at + int(config.access_ttl.total_seconds()),
        "iss": config.issuer,
    }
    if config.audience:
        claims["aud"] = config.audience
    return jwt.encode(claims, config.secret, algorithm=config.algorithm)


def decode_access_token(config: TokenConfig, token: str, *, now: datetime) -> dict:
    """Valida assinatura, issuer, audience, tipo, claims e expiração. Retorna as claims.

    A expiração é checada com `now` passado pelo chamador (relógio controlado em testes).
    """
    if not isinstance(token, str) or not token:
        raise TokenInvalidError("token ausente")
    try:
        claims = jwt.decode(
            token,
            config.secret,
            algorithms=[config.algorithm],
            audience=config.audience,
            issuer=config.issuer,
            # A expiração é checada abaixo com `now`; exp e iat são exigidos por REQUIRED_CLAIMS.
            options={"verify_exp": False},
        )
    except JWTError:
        raise TokenInvalidError("token inválido") from None

    if any(claims.get(name) in (None, "") for name in REQUIRED_CLAIMS):
        raise TokenInvalidError("token sem claims obrigatórias")
    if claims["token_type"] != TOKEN_TYPE_ACCESS:
        raise TokenInvalidError("tipo de token inválido")

    try:
        expires_at = int(claims["exp"])
        issued_at = int(claims["iat"])
    except (TypeError, ValueError):
        raise TokenInvalidError("datas do token inválidas") from None

    current = _epoch(now)
    if issued_at > current + CLOCK_SKEW_SECONDS:
        raise TokenInvalidError("token emitido no futuro")
    if current >= expires_at:
        raise TokenExpiredError("token expirado")
    return claims
