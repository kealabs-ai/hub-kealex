import logging
from datetime import datetime

from app.infrastructure.database.models import Base, Tenant
from app.infrastructure.database.session import SessionLocal, engine


def _init_db():
    try:
        logging.info("[INIT] Database initialization started")
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            tenant = db.query(Tenant).filter_by(slug="kealex").first()
            if not tenant:
                now = datetime.utcnow()
                tenant = Tenant(
                    nome="Kealex", slug="kealex", plano="admin",
                    trial_started_at=None, trial_expires_at=None,
                )
                db.add(tenant)
                db.flush()
            elif tenant.plano == "trial" and tenant.trial_started_at is None:
                tenant.plano = "admin"
                db.flush()
            db.commit()
        logging.info("[INIT] Database initialization completed")
    except Exception as exc:
        logging.error("[INIT] Database initialization failed type=%s", type(exc).__name__)
        raise RuntimeError("Database initialization failed") from None


__all__ = ["_init_db"]