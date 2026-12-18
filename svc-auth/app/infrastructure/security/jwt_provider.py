from datetime import datetime

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

from app.core import clock
from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.core.token_settings import load_token_config
from app.infrastructure.database.models.auth_models import Usuario
from app.shared_auth.tokens import TokenExpiredError, TokenInvalidError, decode_access_token, issue_access_token

bearer = HTTPBearer()


def create_access_token(user: Usuario, session_id: str, now: datetime) -> str:
    role = getattr(user.role, "value", user.role)
    return issue_access_token(
        load_token_config(),
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=str(role),
        session_id=session_id,
        escritorio_id=user.escritorio_id,
        now=now,
    )


def decode_legacy_refresh_token(token: str) -> dict:
    """Valida o refresh JWT emitido antes da troca de sessões. Usado só na conversão única."""
    try:
        payload = jwt.decode(token, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Sessao invalida ou expirada")
    if payload.get("token_type") != "refresh" or not payload.get("sub") or not payload.get("tenant_id"):
        raise HTTPException(401, "Token de renovacao invalido")
    return payload


def verify_checkout_token(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Token inválido")
    if not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token sem tenant ou usuario")
    return payload


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    """Valida o access token: assinatura, expiração, issuer, audience, tipo e claims obrigatórias."""
    try:
        return decode_access_token(load_token_config(), creds.credentials, now=clock.utcnow())
    except TokenExpiredError:
        raise HTTPException(401, "Sessão expirada")
    except TokenInvalidError:
        # Token temporário do fluxo de assinatura: contrato mantido (403) para não aceitá-lo em rotas gerais.
        if _is_pre_register_token(creds.credentials):
            raise HTTPException(403, "Token temporario restrito ao faturamento")
        raise HTTPException(401, "Token inválido")


def _is_pre_register_token(token: str) -> bool:
    try:
        payload = jwt.decode(token, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return False
    return payload.get("pre") is True
