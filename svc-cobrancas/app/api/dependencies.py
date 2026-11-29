from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.core.config import ALGORITHM, SECRET_KEY
from sqlalchemy.orm import Session
from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant

bearer = HTTPBearer()


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("pre") is True:
            raise HTTPException(403, "Token temporario restrito ao faturamento")
        if not payload.get("tenant_id") or not payload.get("sub"):
            raise HTTPException(401, "Token missing tenant/user")
        return enforce_active_tenant(payload, db)
    except JWTError:
        raise HTTPException(401, "Token invalido")

INTERNAL_ROLES = frozenset({"admin", "escritorio", "advogado", "juridico"})


def auth_guard(payload=Depends(verify_token)):
    """Restrict legal-charge operations until client identity linking is approved."""
    if payload.get("role") not in INTERNAL_ROLES:
        raise HTTPException(403, "Acesso negado")
    return payload
