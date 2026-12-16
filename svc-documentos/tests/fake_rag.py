"""Substituto em memória do cliente svc-kea-rag, usado pelos testes da análise documental."""
import uuid

from app.infrastructure.rag_client import RagError


class FakeRag:
    def __init__(self):
        self.documents: dict[str, dict] = {}
        self.index_calls: list[dict] = []
        self.search_calls: list[dict] = []
        self.delete_calls: list[str] = []
        self.fail = False
        self.tokens: list[str] = []

    def _check(self, token: str) -> None:
        self.tokens.append(token)
        if self.fail:
            raise RagError("RAG indisponível")

    def index_document(self, token: str, titulo: str, conteudo: str) -> str:
        self._check(token)
        document_id = str(uuid.uuid4())
        self.documents[document_id] = {"titulo": titulo, "conteudo": conteudo}
        self.index_calls.append({"titulo": titulo, "conteudo": conteudo, "id": document_id})
        return document_id

    def search(self, token: str, pergunta: str, documento_ids: list[str], limite: int = 12) -> list[dict]:
        self._check(token)
        self.search_calls.append({"pergunta": pergunta, "documento_ids": list(documento_ids), "limite": limite})
        return [
            {"documentoId": doc_id, "documentoTitulo": self.documents[doc_id]["titulo"], "ordem": 0,
             "conteudo": self.documents[doc_id]["conteudo"], "score": 1.0}
            for doc_id in documento_ids if doc_id in self.documents
        ]

    def delete_document(self, token: str, documento_id: str) -> None:
        self._check(token)
        self.delete_calls.append(documento_id)
        self.documents.pop(documento_id, None)
