from datetime import datetime, timedelta
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from app.core.config import ALGORITHM, KEALEX_SECRET_KEY, REFRESH_TOKEN_EXPIRE_DAYS, TOKEN_EXPIRE_MINUTES
from app.infrastructure.database.models.auth_models import Usuario

bearer = HTTPBearer()

def create_access_token(user: Usuario) -> str:
    expiration = datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": user.id, "role": user.role, "tenant_id": user.tenant_id, "escritorio_id": user.escritorio_id, "exp": expiration},
        KEALEX_SECRET_KEY,
        ALGORITHM,
    )

def create_refresh_token(user: Usuario) -> str:
    expiration = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    return jwt.encode(
        {"sub": user.id, "tenant_id": user.tenant_id, "token_type": "refresh", "exp": expiration},
        KEALEX_SECRET_KEY,
        ALGORITHM,
    )


def verify_checkout_token(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Token inv\u00e1lido")
    if not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token sem tenant ou usuario")
    return payload


def verify_token(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("pre") is True:
            raise HTTPException(403, "Token temporario restrito ao faturamento")
        if not payload.get("tenant_id") or not payload.get("sub"):
            raise HTTPException(401, "Token sem tenant ou usu�rio")
        return payload
    except JWTError:
        raise HTTPException(401, "Token inválido")
