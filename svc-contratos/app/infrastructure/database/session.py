import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import sessionmaker

load_dotenv()


def _get_database_url() -> URL:
    host = os.getenv("KEALEX_DB_HOST")
    database = os.getenv("KEALEX_DB_NAME")
    username = os.getenv("KEALEX_DB_USER")
    password = os.getenv("KEALEX_DB_PASSWORD")
    if host and database and username and password is not None:
        return URL.create(
            drivername="mysql+pymysql",
            username=username,
            password=password,
            host=host,
            port=int(os.getenv("KEALEX_DB_PORT", "3306")),
            database=database,
            query={"charset": "utf8mb4"},
        )

    raw_database_url = os.getenv("KEALEX_DATABASE_URL")
    if raw_database_url is None or raw_database_url.strip().lower() in {"", "null", "none"}:
        raise RuntimeError(
            "Configure KEALEX_DB_HOST, KEALEX_DB_NAME, KEALEX_DB_USER e "
            "KEALEX_DB_PASSWORD (ou KEALEX_DATABASE_URL)"
        )
    return make_url(raw_database_url.strip())


database_url = _get_database_url()

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_recycle=280,
    pool_size=int(os.getenv("KEALEX_DB_POOL_SIZE", "2")),
    max_overflow=int(os.getenv("KEALEX_DB_MAX_OVERFLOW", "1")),
    pool_timeout=int(os.getenv("KEALEX_DB_POOL_TIMEOUT", "10")),
)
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
