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
            drivername="mysql+pymysql",
            username=username,
            password=password,
            host=host,
            port=int(os.getenv("KEALEX_DB_PORT", "3306")),
            database=database,
        )
    raw = os.getenv("KEALEX_DATABASE_URL")
    if raw is None or raw.strip().lower() in ("", "null", "none"):
        raise RuntimeError("Configure KEALEX_DB_HOST, KEALEX_DB_NAME, KEALEX_DB_USER e KEALEX_DB_PASSWORD (ou KEALEX_DATABASE_URL)")
    return make_url(raw.strip())


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw.strip()) if raw and raw.strip() else default


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw.strip()) if raw and raw.strip() else default


KEALEX_DATABASE_URL = _get_database_url()
KEALEX_SECRET_KEY = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
if not KEALEX_SECRET_KEY:
    raise RuntimeError("KEALEX_SECRET_KEY ou KEALEX_JWT_SECRET precisa estar configurada no ambiente")
ALGORITHM = "HS256"

# Weaviate: acesso interno pelo hostname do serviço no Easypanel, nunca pela URL pública.
# A conexão só é feita quando o adaptador é criado; ausência de configuração vira 503 com mensagem genérica.
WEAVIATE_HTTP_HOST = os.getenv("KEALEX_WEAVIATE_HTTP_HOST", "").strip()
WEAVIATE_HTTP_PORT = _int_env("KEALEX_WEAVIATE_HTTP_PORT", 8080)
WEAVIATE_GRPC_HOST = os.getenv("KEALEX_WEAVIATE_GRPC_HOST", "").strip() or WEAVIATE_HTTP_HOST
WEAVIATE_GRPC_PORT = _int_env("KEALEX_WEAVIATE_GRPC_PORT", 50051)
WEAVIATE_API_KEY = os.getenv("KEALEX_WEAVIATE_API_KEY", "").strip()
WEAVIATE_SECURE = os.getenv("KEALEX_WEAVIATE_SECURE", "false").strip().lower() == "true"
WEAVIATE_TIMEOUT_SECONDS = _int_env("KEALEX_WEAVIATE_TIMEOUT_SECONDS", 30)

# Fragmentação e busca. Mudar o tamanho do trecho exige reindexar os documentos existentes.
RAG_CHUNK_MAX_CHARS = _int_env("KEALEX_RAG_CHUNK_MAX_CHARS", 1200)
RAG_CHUNK_OVERLAP_CHARS = _int_env("KEALEX_RAG_CHUNK_OVERLAP_CHARS", 150)
# alpha = 0 usa só BM25 (palavras exatas); alpha = 1 usa só vetorial (similaridade semântica).
RAG_HYBRID_ALPHA = _float_env("KEALEX_RAG_HYBRID_ALPHA", 0.5)

if RAG_CHUNK_MAX_CHARS <= 0 or not 0 <= RAG_CHUNK_OVERLAP_CHARS < RAG_CHUNK_MAX_CHARS:
    raise RuntimeError("KEALEX_RAG_CHUNK_OVERLAP_CHARS deve ser menor que KEALEX_RAG_CHUNK_MAX_CHARS")
if not 0.0 <= RAG_HYBRID_ALPHA <= 1.0:
    raise RuntimeError("KEALEX_RAG_HYBRID_ALPHA deve estar entre 0 e 1")
