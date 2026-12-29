import re
import uuid
from dataclasses import dataclass

from fastapi import HTTPException, Request
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware

_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


@dataclass(frozen=True)
class AuthContext:
    userId: str
    tenantId: str
    role: str
    requestId: str | None
    correlationId: str | None


def decode_jwt_token(token: str, secret: str, algorithms: tuple[str, ...] | list[str]) -> dict:
    try:
        return jwt.decode(token, secret, algorithms=list(algorithms))
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido ou expirado") from None


def attach_auth_context(request: Request, claims: dict) -> dict:
    request.state.auth = AuthContext(
        userId=str(claims["sub"]),
        tenantId=str(claims["tenant_id"]),
        role=str(claims.get("role") or ""),
        requestId=getattr(request.state, "request_id", None),
        correlationId=getattr(request.state, "correlation_id", None),
    )
    return claims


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
