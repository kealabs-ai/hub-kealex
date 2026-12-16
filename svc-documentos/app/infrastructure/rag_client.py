"""Cliente HTTP do svc-kea-rag (rede interna, sem rota pública no gateway).

O token do próprio usuário é repassado: o RAG valida tenant, papel e escopo dos documentos.
Erros não carregam corpo de resposta nem detalhes de rede para o chamador.
"""
import json
import os
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

# Espelham os limites do svc-kea-rag (app/domain/limits.py).
RAG_MAX_CONTENT_CHARS = 200_000
RAG_MAX_QUERY_CHARS = 2_000
RAG_SEARCH_LIMIT = 12


class RagError(Exception):
    """Serviço RAG não configurado, indisponível ou recusou a operação."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status


def _settings() -> tuple[str, float]:
    base_url = os.getenv("KEALEX_RAG_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        raise RagError("KEALEX_RAG_BASE_URL não configurada")
    timeout = float(os.getenv("KEALEX_RAG_TIMEOUT_SECONDS", "60") or 60)
    return base_url, timeout


def _call(method: str, path: str, token: str, body: Optional[dict] = None) -> Optional[dict]:
    base_url, timeout = _settings()
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except HTTPError as exc:
        # Sem o corpo: pode ecoar conteúdo de documento. Mantém só o status para o chamador decidir.
        raise RagError(f"RAG respondeu {exc.code}", status=exc.code) from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RagError("RAG indisponível") from None
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise RagError("RAG devolveu resposta inválida") from None


def index_document(token: str, titulo: str, conteudo: str) -> str:
    """Indexa o texto extraído e devolve o id do documento no RAG."""
    result = _call("POST", "/k1/lex/rag/documentos", token, {"titulo": titulo[:255], "conteudo": conteudo})
    document_id = result.get("id") if isinstance(result, dict) else None
    if not isinstance(document_id, str) or not document_id:
        raise RagError("RAG devolveu resposta sem identificador")
    return document_id


def search(token: str, pergunta: str, documento_ids: list[str], limite: int = RAG_SEARCH_LIMIT) -> list[dict]:
    """Busca trechos restritos aos documentos informados (ordenados por relevância pelo RAG)."""
    if not documento_ids:
        return []
    result = _call(
        "POST",
        "/k1/lex/rag/busca",
        token,
        {"pergunta": pergunta[:RAG_MAX_QUERY_CHARS], "documentoIds": documento_ids, "limite": limite},
    )
    items = result.get("resultados") if isinstance(result, dict) else None
    if not isinstance(items, list):
        raise RagError("RAG devolveu resposta sem resultados")
    return [item for item in items if isinstance(item, dict)]


def delete_document(token: str, documento_id: str) -> None:
    """Remove o documento do RAG. Documento já inexistente conta como removido (operação idempotente)."""
    try:
        _call("DELETE", f"/k1/lex/rag/documentos/{quote(documento_id, safe='')}", token)
    except RagError as exc:
        if exc.status == 404:
            return
        raise
