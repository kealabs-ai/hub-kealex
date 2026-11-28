import os
import unittest
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session

from app.api.dependencies import verify_token
from app.infrastructure.database.models.configuration_model import (
    AgenteIA,
    Base,
    DriveSource,
    IndexacaoArquivos,
)
from app.infrastructure.database.session import get_db
from app.main import app


class DriveAccessControlTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(
            self.engine,
            tables=[AgenteIA.__table__, DriveSource.__table__, IndexacaoArquivos.__table__],
        )
        with Session(self.engine) as db:
            db.add(AgenteIA(
                id="private-agent", tenant_id="tenant-test", owner_user_id="owner-test",
                nome="Private", provider="groq", modelo="llama-test", publico=False,
            ))
            db.add(AgenteIA(
                id="public-agent", tenant_id="tenant-test", owner_user_id="owner-test",
                nome="Public", provider="groq", modelo="llama-test", publico=True,
            ))
            db.add(DriveSource(
                id="source-test", tenant_id="tenant-test", agente_id="private-agent",
                pasta_id="folder-test", nome_pasta="Legal", service_account="{}", ativo=True,
            ))
            db.add(IndexacaoArquivos(
                id="file-test", tenant_id="tenant-test", source_id="source-test",
                arquivo_id="drive-file-test", nome="Confidencial.pdf", tipo="application/pdf",
                palavras_chave="contrato", conteudo="texto integral confidencial",
                url="https://drive.google.com/file/d/test",
            ))
            db.commit()

        self.payload = {"tenant_id": "tenant-test", "sub": "other-test", "role": "advogado"}
        app.dependency_overrides[verify_token] = lambda: self.payload

        def override_db():
            db = Session(self.engine)
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def request(self, method, path):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
                return client.request(method, path)

    def test_private_agent_context_is_only_visible_to_owner_or_admin(self):
        denied = self.request("GET", "/k1/lex/agentes/private-agent/drive-contexto?prompt=contrato")
        self.assertEqual(denied.status_code, 403)

        self.payload = {**self.payload, "sub": "owner-test"}
        owner = self.request("GET", "/k1/lex/agentes/private-agent/drive-contexto?prompt=contrato")
        self.assertEqual(owner.status_code, 200)
        self.assertEqual(owner.json()["total_encontrado"], 1)

        self.payload = {**self.payload, "sub": "admin-test", "role": "admin"}
        admin = self.request("GET", "/k1/lex/agentes/private-agent/drive-contexto?prompt=contrato")
        self.assertEqual(admin.status_code, 200)

    def test_indexed_file_listing_is_admin_only_and_omits_full_content(self):
        denied = self.request("GET", "/k1/lex/drive-sources/source-test/arquivos")
        self.assertEqual(denied.status_code, 403)

        self.payload = {**self.payload, "role": "admin"}
        allowed = self.request("GET", "/k1/lex/drive-sources/source-test/arquivos")
        self.assertEqual(allowed.status_code, 200)
        response = allowed.json()
        self.assertEqual(len(response), 1)
        self.assertNotIn("conteudo", response[0])
        self.assertNotIn("texto integral confidencial", str(response))


if __name__ == "__main__":
    unittest.main()
