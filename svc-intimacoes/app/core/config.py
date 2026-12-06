import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

load_dotenv()


def _database_url():
    host, name = os.getenv("KEALEX_DB_HOST"), os.getenv("KEALEX_DB_NAME")
    user, password = os.getenv("KEALEX_DB_USER"), os.getenv("KEALEX_DB_PASSWORD")
    if host and name and user and password is not None:
        return URL.create(
            "mysql+pymysql",
            username=user,
            password=password,
            host=host,
            port=int(os.getenv("KEALEX_DB_PORT", "3306")),
            database=name,
        )
    raw = os.getenv("KEALEX_DATABASE_URL", "").strip()
    if raw.lower() in {"", "null", "none"}:
        raise RuntimeError("Configure KEALEX_DB_* or KEALEX_DATABASE_URL")
    return make_url(raw)


KEALEX_DATABASE_URL = _database_url()
KEALEX_SECRET_KEY = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
if not KEALEX_SECRET_KEY:
    raise RuntimeError("Configure KEALEX_SECRET_KEY or KEALEX_JWT_SECRET")
ALGORITHM = "HS256"
