from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.api.dependencies import _require_admin
from app.legacy_context import SessionLocal

router = APIRouter()


@router.get("/health")
def health_simple():
    return {"status": "healthy", "service": "hubkealex"}


@router.get("/debug/db-status")
def debug_db_status(_payload=Depends(_require_admin)):
    """Admin-only connectivity check without database configuration details."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1")).fetchone()
        return {"status": "connected"}
    except Exception:
        return {"status": "error"}


@router.get("/k1/lex/health")
def health():
    return {"status": "ok", "service": "hubkealex"}