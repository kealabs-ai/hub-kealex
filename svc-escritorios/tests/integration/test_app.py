import os
import unittest
from unittest.mock import Mock, patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://user:password@localhost/test"
os.environ["KEALEX_SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient

from app.api.dependencies import verify_token
from app.infrastructure.database.session import get_db
from app.infrastructure.database.models.office_model import Base
from app.main import app


class AppIntegrationTests(unittest.TestCase):
    def test_health_and_existing_office_routes(self):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
                response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "svc-escritorios"})

        paths = {route.path for route in app.routes}
        self.assertIn("/v1/lex/escritorios", paths)
        self.assertIn("/v1/lex/escritorios/associar-codigo", paths)

    def test_client_and_unknown_roles_cannot_list_or_read_offices(self):
        db = Mock()
        actor = {"sub": "principal-1", "tenant_id": "tenant-1", "role": "cliente"}

        def override_db():
            yield db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[verify_token] = lambda: actor
        try:
            with patch.object(Base.metadata, "create_all"):
                with TestClient(app) as client:
                    for role in ("cliente", "unknown"):
                        actor["role"] = role
                        with self.subTest(role=role):
                            listed = client.get("/v1/lex/escritorios")
                            read = client.post("/v1/lex/escritorios/get", json={"id": "office-1"})
                            self.assertEqual(listed.status_code, 403)
                            self.assertEqual(read.status_code, 403)
            db.query.assert_not_called()
            db.execute.assert_not_called()
        finally:
            app.dependency_overrides.clear()
