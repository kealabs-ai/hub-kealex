"""Normalized request identity and correlation context for the central API."""

import hmac
import os
import re
import uuid
from dataclasses import dataclass

from fastapi import Header, HTTPException, Request
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware


ROLE_PERMISSIONS = {
    "admin": ("*:*",),
    "escritorio": ("processos:read", "processos:write", "prazos:read", "prazos:write", "contratos:read", "contratos:write", "calculadoras:read", "calculadoras:execute", "financeiro:read", "financeiro:write", "clientes:read", "clientes:write", "documentos:read", "documentos:write"),
    "advogado": ("processos:read", "processos:write", "prazos:read", "prazos:write", "contratos:read", "contratos:write", "calculadoras:read", "calculadoras:execute", "financeiro:read", "financeiro:write", "clientes:read", "clientes:write", "documentos:read", "documentos:write"),
    "juridico": ("processos:read", "processos:write", "prazos:read", "prazos:write", "contratos:read", "contratos:write", "calculadoras:read", "calculadoras:execute", "financeiro:read", "clientes:read", "documentos:read", "documentos:write"),
    "cliente": ("processos:read", "prazos:read", "contratos:read", "documentos:read"),
}
_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


@dataclass(frozen=True)
class AuthContext:
    userId: str
    tenantId: str
    role: str
    permissions: list[str]
    ip: str | None
    userAgent: str | None
    requestId: str | None
    correlationId: str | None


def decode_jwt_token(token: str, secret: str, algorithms: tuple[str, ...] | list[str]) -> dict:
    try:
        return jwt.decode(token, secret, algorithms=list(algorithms))
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido ou expirado") from None


def attach_auth_context(request: Request, claims: dict) -> dict:
    role = str(claims.get("role") or "")
    permissions = tuple(sorted(set(claims.get("permissions") or ROLE_PERMISSIONS.get(role, ()))))
    context = AuthContext(
        userId=str(claims["sub"]), tenantId=str(claims["tenant_id"]), role=role,
        permissions=list(permissions), ip=request.client.host if request.client else None,
        userAgent=request.headers.get("user-agent"),
        requestId=getattr(request.state, "request_id", None),
        correlationId=getattr(request.state, "correlation_id", None),
    )
    request.state.auth = context
    return {**claims, "permissions": list(permissions)}


def require_permission(context: AuthContext | dict | None, permission: str) -> bool:
    if context is None:
        return False
    permissions = context.get("permissions", ()) if isinstance(context, dict) else context.permissions
    return "*:*" in permissions or permission in permissions


def validate_internal_service_key(candidate: str | None, expected: str | None) -> bool:
    return bool(candidate and expected and hmac.compare_digest(candidate, expected))


def verify_internal_service_key(x_internal_service_key: str | None = Header(default=None, alias="X-Internal-Service-Key")) -> dict:
    expected = os.getenv("KEALEX_INTERNAL_SERVICE_KEY")
    if not expected:
        raise HTTPException(status_code=503, detail="Autenticação interna indisponível")
    if not validate_internal_service_key(x_internal_service_key, expected):
        raise HTTPException(status_code=401, detail="Credencial de serviço inválida")
    return {"service": "internal"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-Id", "")
        if not _SAFE_ID.fullmatch(request_id):
            request_id = str(uuid.uuid4())
        correlation_id = request.headers.get("X-Correlation-Id", "")
        if not _SAFE_ID.fullmatch(correlation_id):
            correlation_id = request_id
        request.state.request_id = request_id
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Correlation-Id"] = correlation_id
        return response
