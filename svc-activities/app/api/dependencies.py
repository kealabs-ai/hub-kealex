from fastapi import Depends, HTTPException

from app.infrastructure.security.jwt_provider import verify_token


def activity_access_guard(token: dict = Depends(verify_token)):
    """Deny client-portal access until login-to-client identity is verified."""
    if token.get("role") == "cliente":
        raise HTTPException(403, "Acesso de cliente indisponivel")
    return token


def get_activity_owner(token: dict):
    user_id, tenant_id = token.get("sub"), token.get("tenant_id")
    if not user_id or not tenant_id:
        raise HTTPException(401, "Token sem usu?rio ou escrit?rio associado")
    return str(user_id), str(tenant_id)
