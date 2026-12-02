from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY, TOKEN_EXPIRE_MINUTES
from app.infrastructure.database.models import Usuario
from app.infrastructure.database.session import bearer, get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant
from app.infrastructure.security.request_context import attach_auth_context, decode_jwt_token

def _make_token(user: Usuario) -> str:
    exp = datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": user.id, "role": user.role, "tenant_id": user.tenant_id, "exp": exp},
        KEALEX_SECRET_KEY, ALGORITHM
    )

def verify_identity_token(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if creds is None:
        raise HTTPException(401, "Credencial Bearer obrigatória")
    try:
        payload = decode_jwt_token(creds.credentials, KEALEX_SECRET_KEY, [ALGORITHM])
        if payload.get("pre") is True:
            raise HTTPException(403, "Token temporario restrito ao faturamento")
        if not payload.get("tenant_id") or not payload.get("sub"):
            raise HTTPException(401, "Token sem tenant ou usu�rio")
        return attach_auth_context(request, payload)
    except JWTError:
        raise HTTPException(401, "Token inválido")


def verify_checkout_token(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if creds is None:
        raise HTTPException(401, "Credencial Bearer obrigatória")
    try:
        payload = decode_jwt_token(creds.credentials, KEALEX_SECRET_KEY, [ALGORITHM])
        if not payload.get("tenant_id") or not payload.get("sub"):
            raise HTTPException(401, "Token sem tenant ou usuario")
        return attach_auth_context(request, payload)
    except JWTError:
        raise HTTPException(401, "Token invalido")


def verify_token(payload=Depends(verify_identity_token), db: Session = Depends(get_db)):
    return enforce_active_tenant(payload, db)


__all__ = ["_make_token", "verify_identity_token", "verify_checkout_token", "verify_token"]
