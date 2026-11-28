import os
import sys
import unittest
import types
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

try:
    import aiofiles  # noqa: F401
except ModuleNotFoundError:
    aiofiles_stub = types.ModuleType("aiofiles")
    def _unexpected_aiofiles_use(*args, **kwargs):
        raise AssertionError("aiofiles is not used by the authorization tests")
    aiofiles_stub.open = _unexpected_aiofiles_use
    sys.modules["aiofiles"] = aiofiles_stub

from fastapi import HTTPException
from fastapi.routing import APIRoute
from app.api.dependencies import repository_access_guard
from app.api.routes.repository_routes import router as repository_router
from app.api.routes.file_routes import router as file_router


class RepositoryAuthorizationTests(unittest.TestCase):
    def test_client_is_denied_and_other_roles_keep_existing_behavior(self):
        with self.assertRaises(HTTPException) as error:
            repository_access_guard({"role": "cliente", "sub": "client-a", "tenant_id": "tenant-a"})
        self.assertEqual(error.exception.status_code, 403)
        for role in ("admin", "escritorio", "advogado", "juridico", None):
            with self.subTest(role=role):
                payload = {"role": role, "sub": "user-a", "tenant_id": "tenant-a"}
                self.assertIs(repository_access_guard(payload), payload)

    def test_every_repository_and_file_route_uses_the_guard(self):
        routes = [route for router in (repository_router, file_router) for route in router.routes if isinstance(route, APIRoute)]
        self.assertEqual(len(routes), 8)
        for route in routes:
            with self.subTest(path=route.path, methods=route.methods):
                self.assertIn(repository_access_guard, {d.call for d in route.dependant.dependencies})


if __name__ == "__main__":
    unittest.main()
