import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "integration-test-secret")

from fastapi.testclient import TestClient
from app.main import app
from app.infrastructure.database.session import get_db
from app.infrastructure.security.jwt_provider import verify_token


class UserRouteTests(unittest.TestCase):
    def test_health_response_is_preserved(self):
        with patch("app.main.initialize_database"):
            with TestClient(app) as client:
                response = client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "svc-usuarios"})

    def test_datajud_denies_client_before_database_or_provider_access(self):
        def unused_db():
            raise AssertionError("database dependency must not run for a denied client")
            yield

        app.dependency_overrides[get_db] = unused_db
        app.dependency_overrides[verify_token] = lambda: {
            "role": "cliente", "sub": "client-1", "tenant_id": "tenant-1"
        }
        try:
            with patch("app.main.initialize_database"):
                with TestClient(app) as client:
                    response = client.post("/v1/lex/usuarios/consultas/datajud", json={
                        "tribunal": "tjsp", "numeroProcesso": "00000000000000000000"
                    })
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["detail"], "Acesso de cliente indisponivel")
        finally:
            app.dependency_overrides.clear()

    def test_existing_user_and_public_key_routes_remain_registered(self):
        routes = {
            (route.path, method)
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        expected = {
            ("/health", "GET"),
            ("/v1/lex/usuarios", "GET"),
            ("/k1/lex/usuarios", "GET"),
            ("/v1/lex/usuarios/list", "POST"),
            ("/v1/lex/usuarios/get", "POST"),
            ("/v1/lex/usuarios", "POST"),
            ("/v1/lex/usuarios/update", "POST"),
            ("/v1/lex/usuarios/delete", "POST"),
            ("/v1/lex/usuarios/modalidade", "POST"),
            ("/v1/lex/usuarios/consultas/datajud", "POST"),
            ("/v1/lex/usuarios/chaves-publicas", "GET"),
            ("/v1/lex/usuarios/me/chaves-publicas", "GET"),
            ("/v1/lex/usuarios/chaves-publicas", "POST"),
            ("/v1/lex/usuarios/me/chaves-publicas", "POST"),
            ("/v1/lex/usuarios/chaves-publicas/{key_id}", "POST"),
            ("/v1/lex/usuarios/me/chaves-publicas/{key_id}", "POST"),
            ("/v1/lex/usuarios/chaves-publicas/{key_id}", "DELETE"),
            ("/v1/lex/usuarios/me/chaves-publicas/{key_id}", "DELETE"),
            ("/v1/lex/usuarios/me", "GET"),
        }
        self.assertTrue(expected.issubset(routes), expected - routes)


if __name__ == "__main__":
    unittest.main()
