from fastapi import Depends, HTTPException

from app.infrastructure.security.jwt_provider import verify_token

def _require_admin(payload=Depends(verify_token)):
    if payload.get("role") != "admin":
        raise HTTPException(403, "Acesso negado")
    return payload


__all__ = ["_require_admin"]


def _deny_unlinked_client(payload=Depends(verify_token)):
    """Keep legal-resource access closed until client identity linking is approved."""
    if payload.get("role") == "cliente":
        raise HTTPException(403, "Client access is unavailable")
    return payload
