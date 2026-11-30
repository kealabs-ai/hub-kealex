import os

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant

bearer = HTTPBearer()


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    secret = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
    if not secret:
        raise HTTPException(503, "Autenticação indisponível")
    try:
        payload = jwt.decode(creds.credentials, secret, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(401, "Token inválido") from None
    if payload.get("pre") is True:
        raise HTTPException(403, "Token temporário não permitido")
    if not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token sem tenant ou usuário")
    payload = enforce_active_tenant(payload, db)
    if payload.get("role") not in {"admin", "escritorio", "advogado", "juridico"}:
        raise HTTPException(403, "Acesso negado")
    return payload


auth_guard = verify_token
