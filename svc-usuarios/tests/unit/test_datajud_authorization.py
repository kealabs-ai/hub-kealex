import os
import sys
import unittest
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import HTTPException
from fastapi.routing import APIRoute
from app.api.dependencies import legal_resource_guard
from app.api.routes.datajud_routes import router


class DataJudAuthorizationTests(unittest.TestCase):
    def test_client_is_denied_and_other_roles_keep_existing_authentication_behavior(self):
        with self.assertRaises(HTTPException) as error:
            legal_resource_guard({"role": "cliente", "sub": "client-a", "tenant_id": "tenant-a"})
        self.assertEqual(error.exception.status_code, 403)
        for role in ("admin", "escritorio", "advogado", "juridico", None):
            with self.subTest(role=role):
                payload = {"role": role, "sub": "user-a", "tenant_id": "tenant-a"}
                self.assertIs(legal_resource_guard(payload), payload)

    def test_datajud_route_uses_legal_resource_guard(self):
        routes = [r for r in router.routes if isinstance(r, APIRoute)]
        self.assertEqual(len(routes), 1)
        self.assertIn(legal_resource_guard, {d.call for d in routes[0].dependant.dependencies})


if __name__ == "__main__":
    unittest.main()
