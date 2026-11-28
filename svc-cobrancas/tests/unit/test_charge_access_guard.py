import os
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

# Synthetic loopback URL only initializes the engine; these tests do not connect.
os.environ['KEALEX_DATABASE_URL'] = 'mysql+pymysql://unit:unit@127.0.0.1/unit'
os.environ['KEALEX_SECRET_KEY'] = 'unit-test-only'

from app.api.dependencies import auth_guard, verify_token
from app.api.routes.cobrancas_routes import router
from app.infrastructure.database.models.cobranca_model import Base
from app.infrastructure.database.session import get_db
from app.main import app


class ChargeAccessGuardTests(unittest.TestCase):
    def test_all_staff_roles_are_accepted(self):
        for role in ("admin", "escritorio", "advogado", "juridico"):
            with self.subTest(role=role):
                payload = {"role": role, "tenant_id": "tenant-a", "sub": "user-a"}
                self.assertIs(auth_guard(payload), payload)

    def test_client_unknown_and_missing_roles_are_denied(self):
        for role in ("cliente", "unknown", None):
            with self.subTest(role=role):
                with self.assertRaises(HTTPException) as error:
                    auth_guard({"role": role, "tenant_id": "tenant-a", "sub": "user-a"})
                self.assertEqual(error.exception.status_code, 403)

    def test_client_request_is_forbidden_before_charge_query(self):
        db = Mock()

        def override_db():
            yield db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[verify_token] = lambda: {
            "role": "cliente", "tenant_id": "tenant-a", "sub": "client-a"
        }
        try:
            with patch.object(Base.metadata, "create_all"):
                with TestClient(app) as client:
                    response = client.get(
                        "/v1/lex/cobrancas",
                        headers={"Authorization": "Bearer synthetic-test-token"},
                    )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 403)
        db.query.assert_not_called()

    def test_every_charge_route_uses_staff_guard_except_asaas_webhook(self):
        routes = [route for route in router.routes if isinstance(route, APIRoute)]
        self.assertTrue(routes)
        protected = [route for route in routes if not route.path.endswith("/webhook")]
        webhook = [route for route in routes if route.path.endswith("/webhook")]
        self.assertTrue(webhook)
        for route in protected:
            with self.subTest(path=route.path, methods=route.methods):
                dependency_calls = {dependency.call for dependency in route.dependant.dependencies}
                self.assertIn(auth_guard, dependency_calls)
        for route in webhook:
            with self.subTest(webhook=route.path):
                dependency_calls = {dependency.call for dependency in route.dependant.dependencies}
                self.assertNotIn(auth_guard, dependency_calls)


if __name__ == "__main__":
    unittest.main()
