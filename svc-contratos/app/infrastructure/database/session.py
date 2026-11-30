import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

database_url = os.getenv("KEALEX_DATABASE_URL")
if not database_url:
    user = os.getenv("KEALEX_DB_USER", "")
    password = os.getenv("KEALEX_DB_PASSWORD", "")
    host = os.getenv("KEALEX_DB_HOST", "localhost")
    port = os.getenv("KEALEX_DB_PORT", "3306")
    name = os.getenv("KEALEX_DB_NAME", "")
    if not all((user, password, name)):
        raise RuntimeError("Configure KEALEX_DATABASE_URL or KEALEX_DB_* database settings")
    database_url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"

engine = create_engine(database_url, pool_pre_ping=True, pool_recycle=280, pool_size=2, max_overflow=1, pool_timeout=10)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
