import os
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://user:password@localhost/test"
os.environ["KEALEX_SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient

from app.infrastructure.database.models.document_model import Base
from app.main import app
from app.api.dependencies import auth_guard
from app.api.routes.document_analysis_routes import require_lawyer
from app.infrastructure.database.session import get_db


class AppIntegrationTests(unittest.TestCase):
    def test_google_auth_url_is_published_and_scoped_to_authenticated_owner(self):
        actor = {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"}
        app.dependency_overrides[auth_guard] = lambda: actor
        try:
            with patch.dict(os.environ, {
                "KEALEX_GOOGLE_OAUTH_CLIENT_ID": "test-client-id",
                "KEALEX_GOOGLE_OAUTH_CLIENT_SECRET": "test-client-secret",
                "KEALEX_GOOGLE_OAUTH_REDIRECT_URI": "https://api.example.test/api/v1/integrations/google/callback",
                "KEALEX_SECRET_KEY": "test-state-signing-key",
            }), patch.object(Base.metadata, "create_all"):
                with TestClient(app) as client:
                    response = client.get(
                        "/api/v1/integrations/google/auth/url",
                        headers={"Authorization": "Bearer test-token"},
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    authorization_url = response.json()["authorizationUrl"]
                    query = parse_qs(urlparse(authorization_url).query)
                    self.assertEqual(query["client_id"], ["test-client-id"])
                    self.assertEqual(query["redirect_uri"], ["https://api.example.test/api/v1/integrations/google/callback"])

                    from app.api.routes.google_drive_integration_routes import _decode_state
                    state = _decode_state(query["state"][0], "test-state-signing-key")
                    self.assertEqual(state["tenant_id"], actor["tenant_id"])
                    self.assertEqual(state["user_id"], actor["sub"])

                    actor["role"] = "cliente"
                    denied = client.get(
                        "/api/v1/integrations/google/auth/url",
                        headers={"Authorization": "Bearer test-token"},
                    )
                    self.assertEqual(denied.status_code, 403)
        finally:
            app.dependency_overrides.clear()

    def test_health_and_document_routes(self):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
                response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "svc-documentos"})

        paths = {route.path for route in app.routes}
        self.assertIn("/v1/lex/documentos", paths)
        self.assertIn("/k1/lex/documentos", paths)
        self.assertIn("/k1/lex/documentos/get", paths)
        self.assertIn("/k1/lex/documentos/by-processo", paths)
        self.assertIn("/k1/lex/documentos/update", paths)
        self.assertIn("/k1/lex/documentos/delete", paths)
        self.assertIn("/k1/lex/analise-documentos/conversas", paths)

    def test_document_metadata_responses_are_not_cached(self):
        db = Mock()
        db.query.return_value.filter_by.return_value.all.return_value = []
        db.query.return_value.filter_by.return_value.first.return_value = None
        db.query.return_value.filter_by.return_value.order_by.return_value.limit.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[auth_guard] = lambda: {
            "role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"
        }
        app.dependency_overrides[require_lawyer] = lambda: {
            "role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"
        }
        try:
            with patch.object(Base.metadata, "create_all"):
                with TestClient(app) as client:
                    health = client.get("/health")
                    documents = client.get("/k1/lex/documentos")
                    analysis = client.get("/k1/lex/analise-documentos/conversas")
                    google = client.get("/api/v1/integrations/google/connection")
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(health.status_code, 200)
        self.assertNotIn("cache-control", health.headers)
        self.assertEqual(documents.status_code, 200)
        self.assertEqual(documents.json(), [])
        self.assertEqual(documents.headers["cache-control"], "private, no-store")
        self.assertEqual(documents.headers["pragma"], "no-cache")
        self.assertEqual(analysis.status_code, 200)
        self.assertEqual(analysis.json(), [])
        self.assertEqual(analysis.headers["cache-control"], "private, no-store")
        self.assertEqual(analysis.headers["pragma"], "no-cache")
        self.assertEqual(google.status_code, 200)
        self.assertEqual(google.json(), {"connected": False, "email": None, "scope": None, "updatedAt": None})
        self.assertEqual(google.headers["cache-control"], "private, no-store")
        self.assertEqual(google.headers["pragma"], "no-cache")
