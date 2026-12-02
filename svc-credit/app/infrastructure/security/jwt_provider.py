from datetime import datetime

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.database.session import get_db

bearer = HTTPBearer(auto_error=False)


def verify_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(401, "Credencial Bearer obrigatória")
    try:
        payload = jwt.decode(credentials.credentials, KEALEX_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise HTTPException(401, "Token inválido") from exc
    if payload.get("pre") is True:
        raise HTTPException(403, "Token temporário restrito ao faturamento")
    if not payload.get("tenant_id") or not payload.get("sub"):
        raise HTTPException(401, "Token sem tenant ou usuário")
    if payload.get("role") != "admin":
        row = db.execute(
            text("SELECT ativo, plano, trial_expires_at, subscription_status, subscription_expires_at FROM tenants WHERE id = :tenant_id"),
            {"tenant_id": payload["tenant_id"]},
        ).mappings().first()
        if not row or not row["ativo"]:
            raise HTTPException(403, "Conta inativa. Regularize sua assinatura para continuar.")
        now = datetime.utcnow()
        if row["plano"] == "trial":
            expiry = row["trial_expires_at"]
            if not expiry or now >= expiry:
                raise HTTPException(403, "Trial expirado. Assine um plano para continuar.")
        elif row["plano"] in ("starter", "professional", "enterprise") and row["subscription_status"] == "active":
            expiry = row["subscription_expires_at"]
            if expiry and now >= expiry:
                raise HTTPException(403, "Sua assinatura expirou. Renove o plano para continuar.")
        else:
            raise HTTPException(403, "Assinatura pendente ou vencida. Regularize o pagamento para continuar.")
    return payload
