import json
import os
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import document_analysis_routes as routes
from app.infrastructure import rag_client
from app.infrastructure.database.models.analysis_model import AnaliseConversa, AnaliseDocumento
from app.infrastructure.database.models.document_model import Base
from app.infrastructure.database.session import get_db
from app.infrastructure.rag_client import RagError
from app.main import app
from tests.fake_rag import FakeRag

ACTOR = {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"}
AUTH = {"Authorization": "Bearer session-token-test"}


def _document(name, chunks, offset=0):
    return SimpleNamespace(
        nome=name,
        paginas=None,
        chunks_json=json.dumps(chunks, ensure_ascii=False),
        created_at=datetime(2026, 1, 1) + timedelta(seconds=offset),
    )


class SelectContextTests(unittest.TestCase):
    def test_every_document_is_represented_for_generic_instructions(self):
        filler = "x" * 1500
        first = _document("contrato.pdf", [{"page": page, "section": None, "text": f"Contrato p{page} {filler}"} for page in range(1, 30)])
        second = _document("aditivo.docx", [{"page": None, "section": "Cláusula 1", "text": "Aditivo inicial"}], offset=1)

        context = routes._select_context([first, second], "Faça um resumo estruturado", max_chars=10_000)

        self.assertIn("[Documento: contrato.pdf, página 1]", context)
        self.assertIn("[Documento: aditivo.docx, seção Cláusula 1]\nAditivo inicial", context)
        self.assertLessEqual(len(context), 10_000 + 2_000)
        self.assertLess(context.index("contrato.pdf"), context.index("aditivo.docx"))

    def test_relevant_chunks_are_prioritized_with_accent_insensitive_terms(self):
        chunks = [{"page": page, "section": None, "text": f"Texto genérico da página {page} " + "y" * 1700} for page in range(1, 40)]
        chunks[30] = {"page": 31, "section": None, "text": "A multa rescisória é de 20% do valor do contrato."}
        document = _document("contrato.pdf", chunks)

        context = routes._select_context([document], "Qual a multa rescisoria?", max_chars=8_000)

        self.assertIn("[Documento: contrato.pdf, página 31]\nA multa rescisória", context)

    def test_chunks_keep_original_order_and_invalid_json_is_ignored(self):
        document = _document("a.txt", [{"text": "primeiro trecho"}, {"text": "segundo trecho sobre prazo"}, {"text": "terceiro"}])
        broken = SimpleNamespace(nome="b.txt", paginas=None, chunks_json="{", created_at=datetime(2026, 1, 1))

        context = routes._select_context([document, broken], "prazo")

        self.assertLess(context.index("primeiro"), context.index("segundo"))
        self.assertLess(context.index("segundo"), context.index("terceiro"))
        self.assertNotIn("b.txt", context)
        self.assertEqual(routes._select_context([broken], "prazo"), "")


class UploadWithoutGoogleDriveTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        with self.Session() as db:
            db.add(AnaliseConversa(id="conv-1", tenant_id="tenant-a", user_id="lawyer-a", titulo="Nova análise documental"))
            db.commit()

        def override_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[routes.require_lawyer] = lambda: ACTOR
        self.rag = FakeRag()
        self._rag_patches = [
            patch.object(rag_client, "index_document", self.rag.index_document),
            patch.object(rag_client, "search", self.rag.search),
            patch.object(rag_client, "delete_document", self.rag.delete_document),
        ]
        for rag_patch in self._rag_patches:
            rag_patch.start()

    def tearDown(self):
        for rag_patch in self._rag_patches:
            rag_patch.stop()
        app.dependency_overrides.clear()

    def test_upload_extracts_text_without_google_drive_connection(self):
        with patch.object(routes, "_scan_document_upload"), patch.object(Base.metadata, "create_all"):
            with TestClient(app, headers=AUTH) as client:
                response = client.post(
                    "/k1/lex/analise-documentos/conversas/conv-1/documentos",
                    files={"file": ("peticao.txt", "Prazo de 15 dias para contestação.".encode("utf-8"), "text/plain")},
                )

        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(body["nome"], "peticao.txt")
        self.assertIsNone(body["driveUrl"])
        with self.Session() as db:
            stored = db.query(AnaliseDocumento).filter_by(conversa_id="conv-1").one()
            self.assertIsNone(stored.drive_file_id)
            self.assertIn("contestação", stored.chunks_json)
            self.assertEqual(db.get(AnaliseConversa, "conv-1").titulo, "peticao.txt")

    def test_error_messages_are_valid_portuguese(self):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app, headers=AUTH) as client:
                response = client.post(
                    "/k1/lex/analise-documentos/conversas/conv-1/documentos",
                    files={"file": ("planilha.xlsx", b"PK", "application/octet-stream")},
                )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["detail"], "Formato não suportado. Envie PDF, DOCX, TXT ou Markdown.")


class RagIntegrationTests(unittest.TestCase):
    """Indexação, remoção e contexto da análise via svc-kea-rag (cliente substituído por FakeRag)."""

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        with self.Session() as db:
            db.add(AnaliseConversa(id="conv-1", tenant_id="tenant-a", user_id="lawyer-a", titulo="Nova análise documental"))
            db.commit()

        def override_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[routes.require_lawyer] = lambda: ACTOR
        self.rag = FakeRag()
        # O startup do app executa create_all no engine real; estes testes usam apenas SQLite em memória.
        self._rag_patches = [
            patch.object(Base.metadata, "create_all"),
            patch.object(rag_client, "index_document", self.rag.index_document),
            patch.object(rag_client, "search", self.rag.search),
            patch.object(rag_client, "delete_document", self.rag.delete_document),
        ]
        for rag_patch in self._rag_patches:
            rag_patch.start()

    def tearDown(self):
        for rag_patch in self._rag_patches:
            rag_patch.stop()
        app.dependency_overrides.clear()

    def _upload(self, client, name="contrato.txt", content=b"Clausula de honorarios e prazo de pagamento."):
        with patch.object(routes, "_scan_document_upload"):
            return client.post(
                "/k1/lex/analise-documentos/conversas/conv-1/documentos",
                files={"file": (name, content, "text/plain")},
            )

    def test_upload_indexes_text_with_session_token_and_stores_rag_id(self):
        with TestClient(app, headers=AUTH) as client:
            response = self._upload(client)

        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(self.rag.tokens, ["session-token-test"])
        self.assertEqual(self.rag.index_calls[0]["titulo"], "contrato.txt")
        with self.Session() as db:
            stored = db.query(AnaliseDocumento).one()
            self.assertEqual(stored.rag_documento_id, self.rag.index_calls[0]["id"])

    def test_upload_without_session_token_is_rejected_before_rag(self):
        with TestClient(app) as client:
            response = self._upload(client)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.rag.index_calls, [])

    def test_rag_outage_fails_closed_and_stores_nothing(self):
        self.rag.fail = True
        with TestClient(app, headers=AUTH) as client:
            response = self._upload(client)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("RAG", response.text)
        with self.Session() as db:
            self.assertEqual(db.query(AnaliseDocumento).count(), 0)

    def test_mysql_commit_failure_removes_indexed_document(self):
        with TestClient(app, headers=AUTH) as client, patch.object(
            Session, "commit", side_effect=SQLAlchemyError("simulated commit failure")
        ):
            response = self._upload(client)

        self.assertEqual(response.status_code, 500)
        self.assertEqual(self.rag.delete_calls, [self.rag.index_calls[0]["id"]])
        self.assertEqual(self.rag.documents, {})

    def test_oversized_text_is_rejected_before_indexing(self):
        with patch.object(rag_client, "RAG_MAX_CONTENT_CHARS", 10), TestClient(app, headers=AUTH) as client:
            response = self._upload(client)

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.rag.index_calls, [])

    def test_deleting_document_removes_rag_document_first(self):
        with TestClient(app, headers=AUTH) as client:
            uploaded = self._upload(client)
            deleted = client.delete(f"/k1/lex/analise-documentos/conversas/conv-1/documentos/{uploaded.json()['id']}")

        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.rag.delete_calls, [self.rag.index_calls[0]["id"]])
        with self.Session() as db:
            self.assertEqual(db.query(AnaliseDocumento).count(), 0)

    def test_rag_failure_on_delete_keeps_mysql_row_for_retry(self):
        with TestClient(app, headers=AUTH) as client:
            uploaded = self._upload(client)
            self.rag.fail = True
            deleted = client.delete(f"/k1/lex/analise-documentos/conversas/conv-1/documentos/{uploaded.json()['id']}")

        self.assertEqual(deleted.status_code, 503)
        with self.Session() as db:
            self.assertEqual(db.query(AnaliseDocumento).count(), 1)

    def test_deleting_conversation_removes_all_rag_documents_before_rows(self):
        with TestClient(app, headers=AUTH) as client:
            self._upload(client, "a.txt", b"primeiro documento")
            self._upload(client, "b.txt", b"segundo documento")
            deleted = client.delete("/k1/lex/analise-documentos/conversas/conv-1")

        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(len(self.rag.delete_calls), 2)
        self.assertEqual(self.rag.documents, {})

    def test_document_context_searches_only_conversation_documents_and_cites_names(self):
        indexed = [
            SimpleNamespace(nome="contrato.pdf", rag_documento_id="doc-1", paginas=None, chunks_json="[]"),
            SimpleNamespace(nome="aditivo.docx", rag_documento_id="doc-2", paginas=None, chunks_json="[]"),
        ]
        self.rag.documents = {
            "doc-1": {"titulo": "contrato.pdf", "conteudo": "multa rescisoria de 20%"},
            "doc-2": {"titulo": "aditivo.docx", "conteudo": "prazo prorrogado"},
            "outro": {"titulo": "fora.pdf", "conteudo": "multa de outra analise"},
        }

        context = routes._document_context("session-token-test", indexed, "qual a multa?")

        self.assertEqual(self.rag.search_calls[0]["documento_ids"], ["doc-1", "doc-2"])
        self.assertIn("[Documento: contrato.pdf, trecho 1]\nmulta rescisoria de 20%", context)
        self.assertNotIn("outra analise", context)

    def test_legacy_documents_without_rag_id_use_local_selection(self):
        legacy = SimpleNamespace(nome="antigo.txt", rag_documento_id=None, paginas=None,
                                 chunks_json=json.dumps([{"text": "prazo de 15 dias"}]))

        context = routes._document_context("session-token-test", [legacy], "prazo")

        self.assertEqual(self.rag.search_calls, [])
        self.assertIn("[Documento: antigo.txt]\nprazo de 15 dias", context)

    def test_search_outage_during_answer_is_503(self):
        self.rag.fail = True
        document = SimpleNamespace(nome="contrato.pdf", rag_documento_id="doc-1")
        with self.assertRaises(HTTPException) as raised:
            routes._document_context("session-token-test", [document], "prazo")
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
