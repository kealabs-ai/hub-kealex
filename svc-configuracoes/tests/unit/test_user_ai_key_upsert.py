import os
import unittest
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.dependencies import verify_token
from app.infrastructure.database.models.configuration_model import Base, UserApiKey
from app.infrastructure.database.session import get_db
from app.main import app

ROUTE = "/k1/lex/configuracoes/ia/minhas-chaves"
PAYLOAD = {"tenant_id": "tenant-test", "sub": "user-test", "role": "advogado"}
PATCHES = (
    "app.api.routes.configuration_routes._validate_model_provider",
    "app.api.routes.configuration_routes._validate_user_api_key",
)


class UserAiKeyUpsertTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine, tables=[UserApiKey.__table__])

        app.dependency_overrides[verify_token] = lambda: PAYLOAD

        def override_db():
            db = Session(self.engine)
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        self.patchers = [patch(target) for target in PATCHES]
        for patcher in self.patchers:
            patcher.start()
        self.client = TestClient(app)

    def tearDown(self):
        for patcher in self.patchers:
            patcher.stop()
        app.dependency_overrides.clear()
        self.engine.dispose()

    def _body(self, api_key, is_active=True):
        return {"tipo": "modelo", "provider": "groq", "model": "llama-test", "api_key": api_key, "is_active": is_active}

    def _rows(self):
        with Session(self.engine) as db:
            return db.query(UserApiKey).filter_by(user_id="user-test", provider="groq", model="llama-test").all()

    def test_create_then_same_provider_and_model_updates_instead_of_failing(self):
        first = self.client.post(ROUTE, json=self._body("chave-antiga-1234567890"))
        self.assertEqual(first.status_code, 201)
        first_encrypted = self._rows()[0].api_key_encrypted

        second = self.client.post(ROUTE, json=self._body("chave-nova-0987654321"))

        self.assertEqual(second.status_code, 200)
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertNotEqual(rows[0].api_key_encrypted, first_encrypted)
        self.assertEqual(second.json()["id"], first.json()["id"])

    def test_update_keeps_single_active_key_per_user(self):
        self.client.post(ROUTE, json=self._body("chave-um-1234567890"))
        with Session(self.engine) as db:
            db.add(UserApiKey(
                id="outra-chave", tenant_id="tenant-test", user_id="user-test", created_by="user-test",
                provider="openai", tipo="modelo", model="gpt-test", api_key_encrypted="x", is_active=True,
            ))
            db.commit()

        response = self.client.post(ROUTE, json=self._body("chave-dois-1234567890", is_active=True))

        self.assertEqual(response.status_code, 200)
        with Session(self.engine) as db:
            active = db.query(UserApiKey).filter_by(user_id="user-test", is_active=True).all()
        self.assertEqual([row.model for row in active], ["llama-test"])


if __name__ == "__main__":
    unittest.main()
