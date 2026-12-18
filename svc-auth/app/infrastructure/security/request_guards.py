import os

from fastapi import HTTPException, Request

CLIENT_HEADER = "X-Kealex-Client"
CLIENT_HEADER_VALUE = "web"


def _allowed_origins() -> set[str]:
    raw = os.getenv("KEALEX_CORS_ALLOWED_ORIGINS", "")
    return {origin.strip().rstrip("/").lower() for origin in raw.split(",") if origin.strip()}


def require_trusted_origin(request: Request) -> None:
    """Defesa contra CSRF nos endpoints /auth: o Origin precisa estar na lista de origens permitidas."""
    origin = (request.headers.get("origin") or "").strip().rstrip("/").lower()
    if not origin or origin not in _allowed_origins():
        raise HTTPException(403, "Origem não permitida")


def require_web_client(request: Request) -> None:
    """Exige o header customizado do cliente web. Um form cross-site não consegue enviá-lo sem preflight."""
    if request.headers.get(CLIENT_HEADER) != CLIENT_HEADER_VALUE:
        raise HTTPException(403, "Cliente não permitido")
