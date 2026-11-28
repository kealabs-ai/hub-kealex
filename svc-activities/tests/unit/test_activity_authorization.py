import os
import sys
import unittest
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

# Synthetic loopback URL only initializes the engine; these tests do not connect.
os.environ['KEALEX_DATABASE_URL'] = 'mysql+pymysql://unit:unit@127.0.0.1/unit'
os.environ['KEALEX_SECRET_KEY'] = 'unit-test-only'

from fastapi import HTTPException
from fastapi.routing import APIRoute
from app.api.dependencies import activity_access_guard
from app.api.routes.activity_routes import router


class ActivityAuthorizationTests(unittest.TestCase):
    def test_client_role_is_denied_and_existing_non_client_roles_are_preserved(self):
        with self.assertRaises(HTTPException) as error:
            activity_access_guard({"role": "cliente", "sub": "client-a", "tenant_id": "tenant-a"})
        self.assertEqual(error.exception.status_code, 403)
        for role in ("admin", "escritorio", "advogado", "juridico", None):
            with self.subTest(role=role):
                token = {"role": role, "sub": "user-a", "tenant_id": "tenant-a"}
                self.assertIs(activity_access_guard(token), token)

    def test_every_service_activity_route_uses_the_client_access_guard(self):
        routes = [route for route in router.routes if isinstance(route, APIRoute)]
        self.assertTrue(routes)
        for route in routes:
            with self.subTest(path=route.path, methods=route.methods):
                dependency_calls = {dependency.call for dependency in route.dependant.dependencies}
                self.assertIn(activity_access_guard, dependency_calls)


if __name__ == "__main__":
    unittest.main()
