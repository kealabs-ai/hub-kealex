import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

load_dotenv()


def _get_database_url():
    host = os.getenv("KEALEX_DB_HOST")
    database = os.getenv("KEALEX_DB_NAME")
    username = os.getenv("KEALEX_DB_USER")
    password = os.getenv("KEALEX_DB_PASSWORD")
    if host and database and username and password is not None:
        return URL.create(
            "mysql+pymysql", username=username, password=password, host=host,
            port=int(os.getenv("KEALEX_DB_PORT", "3306")), database=database,
        )
    raw = os.getenv("KEALEX_DATABASE_URL")
    if not raw or raw.strip().lower() in {"null", "none"}:
        raise RuntimeError("Configure KEALEX_DB_* or KEALEX_DATABASE_URL")
    return make_url(raw.strip())


KEALEX_DATABASE_URL = _get_database_url()
KEALEX_SECRET_KEY = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
if not KEALEX_SECRET_KEY:
    raise RuntimeError("Configure KEALEX_SECRET_KEY or KEALEX_JWT_SECRET")
ALGORITHM = "HS256"
KEALEX_ASAAS_API_KEY = os.getenv("KEALEX_ASAAS_API_KEY", "")
ASAAS_BASE = os.getenv("KEALEX_ASAAS_BASE_URL", "").rstrip("/")
