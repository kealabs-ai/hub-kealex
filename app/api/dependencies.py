from fastapi import Depends, HTTPException, Request

from app.infrastructure.security.jwt_provider import verify_token
from app.infrastructure.security.request_context import require_permission as context_has_permission
from app.infrastructure.security.request_context import verify_internal_service_key


def require_permission(permission: str):
    def dependency(request: Request, payload=Depends(verify_token)):
        if not context_has_permission(getattr(request.state, "auth", None), permission):
            raise HTTPException(403, "Permissão insuficiente")
        return payload
    return dependency

def _require_admin(payload=Depends(verify_token)):
    if payload.get("role") != "admin":
        raise HTTPException(403, "Acesso negado")
    return payload


__all__ = ["_require_admin", "_deny_unlinked_client", "require_permission", "verify_internal_service_key"]


def _deny_unlinked_client(payload=Depends(verify_token)):
    """Keep legal-resource access closed until client identity linking is approved."""
    if payload.get("role") == "cliente":
        raise HTTPException(403, "Client access is unavailable")
    return payload
