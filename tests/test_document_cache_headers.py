import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@127.0.0.1/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi.testclient import TestClient

from app.legacy_context import get_db, verify_token
from app.main import app


class CentralDocumentCacheHeaderTests(unittest.TestCase):
    def test_document_metadata_response_is_not_cached(self):
        db = Mock()
        db.query.return_value.filter_by.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[verify_token] = lambda: {
            "role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"
        }
        try:
            with patch("app.main._init_db"):
                with TestClient(app) as client:
                    response = client.get("/k1/lex/documentos")
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        self.assertEqual(response.headers["pragma"], "no-cache")


if __name__ == "__main__":
    unittest.main()
