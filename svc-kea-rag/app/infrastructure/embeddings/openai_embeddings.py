"""Cliente HTTP de embeddings compatível com a API /embeddings da OpenAI.

Configuração por ambiente (nunca logada):
- KEALEX_RAG_EMBEDDING_API_KEY (obrigatória)
- KEALEX_RAG_EMBEDDING_BASE_URL (opcional, padrão https://api.openai.com/v1)
- KEALEX_RAG_EMBEDDING_MODEL (opcional, padrão text-embedding-3-small)
"""
import json
import os
import urllib.error
import urllib.request

EMBEDDING_BATCH_SIZE = 64
DEFAULT_EMBEDDING_BASE_URL = "https://api.openai.com/v1"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


class EmbeddingUnavailable(RuntimeError):
    """Erro com mensagem segura para o cliente: nunca contém corpo de resposta do provedor."""


def embedding_model_name() -> str:
    return (os.getenv("KEALEX_RAG_EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL).strip()


def _config() -> tuple[str, str, str]:
    api_key = (os.getenv("KEALEX_RAG_EMBEDDING_API_KEY") or "").strip()
    if not api_key:
        raise EmbeddingUnavailable("O serviço de embeddings não está configurado.")
    base_url = (os.getenv("KEALEX_RAG_EMBEDDING_BASE_URL") or DEFAULT_EMBEDDING_BASE_URL).strip().rstrip("/")
    return api_key, base_url, embedding_model_name()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Gera um vetor por texto, na mesma ordem. Lança EmbeddingUnavailable em qualquer falha."""
    if not texts:
        return []
    api_key, base_url, model = _config()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
        vectors.extend(_request_batch(api_key, base_url, model, texts[start:start + EMBEDDING_BATCH_SIZE]))
    return vectors


def _request_batch(api_key: str, base_url: str, model: str, batch: list[str]) -> list[list[float]]:
    request = urllib.request.Request(
        f"{base_url}/embeddings",
        data=json.dumps({"model": model, "input": batch}).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
        items = sorted(payload.get("data", []), key=lambda item: item.get("index", 0))
        vectors = [[float(value) for value in item["embedding"]] for item in items]
    except urllib.error.HTTPError as exc:
        raise EmbeddingUnavailable(f"O provedor de embeddings respondeu com erro ({exc.code}).") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EmbeddingUnavailable("Não foi possível conectar ao provedor de embeddings.") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise EmbeddingUnavailable("Resposta inválida do provedor de embeddings.") from exc
    if len(vectors) != len(batch):
        raise EmbeddingUnavailable("Resposta incompleta do provedor de embeddings.")
    return vectors
