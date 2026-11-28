import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/client_authorization_test"
os.environ["KEALEX_SECRET_KEY"] = "client-authorization-unit-test-only"

from fastapi.testclient import TestClient
from jose import jwt
from app.infrastructure.database.models.client_model import Base, Cliente
from app.infrastructure.database.session import get_db
from app.main import app


class ClientAuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(cls.engine)
        with cls.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE tenants (id VARCHAR(36) PRIMARY KEY, ativo BOOLEAN NOT NULL, "
                "plano VARCHAR(32) NOT NULL, trial_expires_at DATETIME NULL, "
                "subscription_status VARCHAR(32) NULL, subscription_expires_at DATETIME NULL)"
            ))
        cls.Session = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.engine.dispose()

    def setUp(self):
        self.tenant_a = str(uuid4())
        self.tenant_b = str(uuid4())
        self.lawyer_a = str(uuid4())
        self.lawyer_b = str(uuid4())
        self.admin_a = str(uuid4())
        self.client_a = str(uuid4())
        self.client_b = str(uuid4())
        self.client_other_tenant = str(uuid4())
        with self.Session.begin() as db:
            db.execute(text(
                "INSERT INTO tenants (id, ativo, plano, trial_expires_at) "
                "VALUES (:a, 1, 'trial', :expires), (:b, 1, 'trial', :expires)"
            ), {"a": self.tenant_a, "b": self.tenant_b, "expires": datetime.utcnow() + timedelta(days=7)})
            db.add_all([
                Cliente(id=self.client_a, tenant_id=self.tenant_a, advogado_id=self.lawyer_a,
                        nome="Cliente A", email="a@example.test"),
                Cliente(id=self.client_b, tenant_id=self.tenant_a, advogado_id=self.lawyer_b,
                        nome="Cliente B", email="b@example.test"),
                Cliente(id=self.client_other_tenant, tenant_id=self.tenant_b, advogado_id=self.lawyer_a,
                        nome="Cliente Outro Tenant", email="other@example.test"),
            ])

        def override_db():
            with self.Session() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        with patch("app.main.initialize_database"):
            self.client = TestClient(app)
            self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        app.dependency_overrides.clear()
        with self.Session.begin() as db:
            db.query(Cliente).delete()
            db.execute(text("DELETE FROM tenants"))

    def headers(self, tenant_id, user_id, role):
        token = jwt.encode(
            {"tenant_id": tenant_id, "sub": user_id, "role": role},
            "client-authorization-unit-test-only",
            algorithm="HS256",
        )
        return {"Authorization": f"Bearer {token}"}

    def test_lawyer_list_and_search_are_scoped_to_tenant_and_assignment(self):
        headers = self.headers(self.tenant_a, self.lawyer_a, "advogado")
        listed = self.client.get("/v1/lex/clientes", headers=headers)
        searched = self.client.get("/v1/lex/clientes/search?q=Cliente", headers=headers)
        self.assertEqual([row["id"] for row in listed.json()], [self.client_a])
        self.assertEqual([row["id"] for row in searched.json()["items"]], [self.client_a])

    def test_lawyer_cannot_get_update_or_delete_another_lawyers_or_tenants_client(self):
        headers = self.headers(self.tenant_a, self.lawyer_a, "advogado")
        for client_id in (self.client_b, self.client_other_tenant):
            with self.subTest(client_id=client_id):
                self.assertEqual(self.client.post("/v1/lex/clientes/get", json={"id": client_id}, headers=headers).status_code, 404)
                self.assertEqual(self.client.post("/v1/lex/clientes/update", json={"id": client_id, "nome": "Alterado"}, headers=headers).status_code, 404)
                self.assertEqual(self.client.post("/v1/lex/clientes/delete", json={"id": client_id}, headers=headers).status_code, 404)
        with self.Session() as db:
            self.assertEqual(db.get(Cliente, self.client_b).nome, "Cliente B")
            self.assertEqual(db.get(Cliente, self.client_other_tenant).nome, "Cliente Outro Tenant")

    def test_admin_can_read_other_lawyer_client_only_in_own_tenant(self):
        headers = self.headers(self.tenant_a, self.admin_a, "admin")
        listed = self.client.get("/v1/lex/clientes", headers=headers)
        self.assertEqual({row["id"] for row in listed.json()}, {self.client_a, self.client_b})
        cross_tenant = self.client.post("/v1/lex/clientes/get", json={"id": self.client_other_tenant}, headers=headers)
        self.assertEqual(cross_tenant.status_code, 404)

    def test_unapproved_roles_are_denied(self):
        for role in ("cliente", "escritorio", "juridico"):
            with self.subTest(role=role):
                response = self.client.get(
                    "/v1/lex/clientes",
                    headers=self.headers(self.tenant_a, str(uuid4()), role),
                )
                self.assertEqual(response.status_code, 403)

    def test_trial_without_expiration_is_denied(self):
        with self.Session.begin() as db:
            db.execute(text("UPDATE tenants SET trial_expires_at = NULL WHERE id = :id"), {"id": self.tenant_a})
        response = self.client.get(
            "/v1/lex/clientes",
            headers=self.headers(self.tenant_a, self.lawyer_a, "advogado"),
        )
        self.assertEqual(response.status_code, 403)

    def test_create_uses_tenant_and_lawyer_from_verified_token(self):
        headers = self.headers(self.tenant_a, self.lawyer_a, "advogado")
        response = self.client.post(
            "/v1/lex/clientes",
            headers=headers,
            json={"nome": "Novo Cliente", "email": "novo@example.com", "tenantId": self.tenant_b, "advogadoId": self.lawyer_b},
        )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["tenantId"], self.tenant_a)
        self.assertEqual(response.json()["advogadoId"], self.lawyer_a)


if __name__ == "__main__":
    unittest.main()


