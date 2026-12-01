from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant

bearer = HTTPBearer()
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(creds.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Token inválido") from None
    if payload.get("pre") is True or not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token inválido para este recurso")
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")
    return enforce_active_tenant(payload, db)


auth_guard = verify_token
