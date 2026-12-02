import os

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant
from app.infrastructure.security.request_context import assert_permission, attach_auth_context, decode_jwt_token, verify_internal_service_key

bearer = HTTPBearer(auto_error=False)


def verify_token(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    if creds is None:
        raise HTTPException(401, "Credencial Bearer obrigatória")
    secret = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
    if not secret:
        raise HTTPException(503, "Autenticação indisponível")
    try:
        payload = decode_jwt_token(creds.credentials, secret, ["HS256"])
    except JWTError:
        raise HTTPException(401, "Token inválido") from None
    if payload.get("pre") is True:
        raise HTTPException(403, "Token temporário não permitido")
    if not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token sem tenant ou usuário")
    payload = enforce_active_tenant(payload, db)
    if payload.get("role") not in {"admin", "escritorio", "advogado", "juridico"}:
        raise HTTPException(403, "Acesso negado")
    return attach_auth_context(request, payload)


auth_guard = verify_token


def require_permission(permission: str):
    def dependency(request: Request, payload=Depends(auth_guard)):
        assert_permission(getattr(request.state, "auth", None), permission)
        return payload
    return dependency


__all__ = ["auth_guard", "require_permission", "verify_internal_service_key"]
