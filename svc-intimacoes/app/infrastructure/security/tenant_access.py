from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session


def _as_datetime(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return value.replace(tzinfo=None) if value.tzinfo else value
    return value


def enforce_active_tenant(payload: dict, db: Session) -> dict:
    if payload.get("role") == "admin":
        return payload
    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=403, detail="Conta sem tenant associado")
    row = db.execute(
        text(
            "SELECT ativo, plano, trial_expires_at, subscription_status, "
            "subscription_expires_at FROM tenants WHERE id=:tenant_id"
        ),
        {"tenant_id": tenant_id},
    ).mappings().first()
    if row is None or not row["ativo"]:
        raise HTTPException(status_code=403, detail="Conta inativa")
    now = datetime.utcnow()
    if row["plano"] == "trial":
        expires = _as_datetime(row["trial_expires_at"])
        if not expires or now >= expires:
            raise HTTPException(status_code=403, detail="Trial expirado")
    elif row["plano"] in ("starter", "professional", "enterprise") and row["subscription_status"] == "active":
        expires = _as_datetime(row["subscription_expires_at"])
        if row["subscription_expires_at"] is not None and (expires is None or now >= expires):
            raise HTTPException(status_code=403, detail="Assinatura expirada")
    else:
        raise HTTPException(status_code=403, detail="Assinatura inativa")
    return payload
