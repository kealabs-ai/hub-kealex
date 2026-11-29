import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

load_dotenv()


def get_database_url():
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
        )

    raw = os.getenv("KEALEX_DATABASE_URL")
    if raw is None or raw.strip().lower() in ("", "null", "none"):
        raise RuntimeError(
            "Configure KEALEX_DB_HOST, KEALEX_DB_NAME, KEALEX_DB_USER e "
            "KEALEX_DB_PASSWORD (ou KEALEX_DATABASE_URL)"
        )
    return make_url(raw.strip())


KEALEX_DATABASE_URL = get_database_url()
KEALEX_SECRET_KEY = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
if not KEALEX_SECRET_KEY:
    raise RuntimeError("KEALEX_SECRET_KEY ou KEALEX_JWT_SECRET precisa estar configurada no ambiente")

ALGORITHM = "HS256"
STORAGE_PATH = os.getenv("STORAGE_PATH", "/tmp/repositorios")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
if MAX_UPLOAD_BYTES < 1:
    raise RuntimeError("MAX_UPLOAD_BYTES precisa ser maior que zero")

KEALEX_CLAMD_HOST = os.getenv("KEALEX_CLAMD_HOST", "").strip()
KEALEX_CLAMD_PORT = int(os.getenv("KEALEX_CLAMD_PORT", "3310"))
KEALEX_CLAMD_TIMEOUT_SECONDS = float(os.getenv("KEALEX_CLAMD_TIMEOUT_SECONDS", "120"))
if not 1 <= KEALEX_CLAMD_PORT <= 65535 or KEALEX_CLAMD_TIMEOUT_SECONDS <= 0:
    raise RuntimeError("Configuracao ClamAV invalida")
