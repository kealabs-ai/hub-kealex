from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.database.session import get_db
from app.infrastructure.security.request_context import attach_auth_context, decode_jwt_token
from app.infrastructure.security.tenant_access import enforce_active_tenant

bearer = HTTPBearer(auto_error=False)
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def verify_token(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if creds is None:
        raise HTTPException(status_code=401, detail="Credencial Bearer obrigatória")
    payload = decode_jwt_token(creds.credentials, KEALEX_SECRET_KEY, [ALGORITHM])
    if payload.get("pre") is True or not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Token inválido para este recurso")
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Acesso negado")
    payload = enforce_active_tenant(payload, db)
    return attach_auth_context(request, payload)
