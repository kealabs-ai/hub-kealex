import json
import os
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import document_analysis_routes as routes
from app.infrastructure.database.models.analysis_model import AnaliseConversa, AnaliseDocumento
from app.infrastructure.database.models.document_model import Base
from app.infrastructure.database.session import get_db
from app.main import app

ACTOR = {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"}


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

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_upload_extracts_text_without_google_drive_connection(self):
        with patch.object(routes, "_scan_document_upload"), patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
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
            with TestClient(app) as client:
                response = client.post(
                    "/k1/lex/analise-documentos/conversas/conv-1/documentos",
                    files={"file": ("planilha.xlsx", b"PK", "application/octet-stream")},
                )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["detail"], "Formato não suportado. Envie PDF, DOCX, TXT ou Markdown.")


if __name__ == "__main__":
    unittest.main()
