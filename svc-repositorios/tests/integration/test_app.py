import os
import unittest
import sys
import types
from unittest.mock import patch

os.environ["KEALEX_DATABASE_URL"] = "sqlite:///./integration_test.db"
os.environ["KEALEX_SECRET_KEY"] = "integration-test-secret"

try:
    import aiofiles  # noqa: F401
except ModuleNotFoundError:
    aiofiles_stub = types.ModuleType("aiofiles")
    def _unexpected_aiofiles_use(*args, **kwargs):
        raise AssertionError("aiofiles is not used by the authorization tests")
    aiofiles_stub.open = _unexpected_aiofiles_use
    sys.modules["aiofiles"] = aiofiles_stub

from fastapi.testclient import TestClient

from app.main import app
from app.infrastructure.database.models.repository_model import Base
from app.infrastructure.database.session import get_db
from app.api.dependencies import verify_token


class AppIntegrationTests(unittest.TestCase):
    def test_client_is_denied_before_repository_database_access(self):
        def unused_db():
            raise AssertionError("database dependency must not run for a denied client")
            yield

        app.dependency_overrides[get_db] = unused_db
        app.dependency_overrides[verify_token] = lambda: {
            "role": "cliente", "sub": "client-1", "tenant_id": "tenant-1"
        }
        try:
            with patch.object(Base.metadata, "create_all"):
                with TestClient(app) as client:
                    response = client.get("/k1/lex/repositorios")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["detail"], "Acesso de cliente indisponivel")
        finally:
            app.dependency_overrides.clear()

    def test_health_and_existing_repository_routes(self):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
                response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "svc-repositorios"})
        paths = {route.path for route in app.routes}
        self.assertIn("/k1/lex/repositorios", paths)
        self.assertIn("/k1/lex/repositorios/{repo_id}/upload", paths)
        self.assertIn("/k1/lex/repositorios/{repo_id}/scan", paths)


if __name__ == "__main__":
    unittest.main()
