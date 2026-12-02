from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant
from app.infrastructure.security.request_context import assert_permission, attach_auth_context, decode_jwt_token, verify_internal_service_key

bearer = HTTPBearer(auto_error=False)
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def verify_token(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    if creds is None:
        raise HTTPException(401, "Credencial Bearer obrigatória")
    try:
        payload = decode_jwt_token(creds.credentials, KEALEX_SECRET_KEY, [ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Token inválido") from None
    if payload.get("pre") is True or not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token inválido para este recurso")
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")
    payload = enforce_active_tenant(payload, db)
    return attach_auth_context(request, payload)


auth_guard = verify_token


def require_permission(permission: str):
    def dependency(request: Request, payload=Depends(auth_guard)):
        assert_permission(getattr(request.state, "auth", None), permission)
        return payload
    return dependency
