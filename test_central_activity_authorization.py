import os
import sys
import types
import unittest
from datetime import datetime
import uuid

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import Depends, HTTPException
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from app.api.schemas.schemas import (ActivityCreateIn, ActivityUpdateIn, ActivityColumnCreateIn, ActivityColumnUpdateIn, ActivityIdIn)

legacy_context = types.ModuleType("app.legacy_context")
for name, value in {
    "Activity": type("Activity", (), {}),
    "ActivityColumn": type("ActivityColumn", (), {}),
    "ActivityColumnCreateIn": ActivityColumnCreateIn,
    "ActivityColumnUpdateIn": ActivityColumnUpdateIn,
    "ActivityCreateIn": ActivityCreateIn,
    "ActivityIdIn": ActivityIdIn,
    "ActivityUpdateIn": ActivityUpdateIn,
    "Depends": Depends, "HTTPException": HTTPException, "Session": Session,
    "_activity_column_json": lambda row: row, "_activity_json": lambda row: row,
    "_activity_owner": lambda payload: ("user", "tenant"),
    "_ensure_activity_columns": lambda db, user, tenant: [],
    "datetime": datetime, "get_db": lambda: None, "uuid": uuid,
    "verify_token": lambda: {},
}.items():
    setattr(legacy_context, name, value)

previous_context = sys.modules.get("app.legacy_context")
previous_routes = sys.modules.get("app.api.routes.activity_routes")
sys.modules["app.legacy_context"] = legacy_context
try:
    import app.api.routes.activity_routes as routes_module
finally:
    imported_routes = sys.modules.get("app.api.routes.activity_routes")
    if previous_routes is None:
        sys.modules.pop("app.api.routes.activity_routes", None)
        package = sys.modules.get("app.api.routes")
        if package and hasattr(package, "activity_routes") and getattr(package, "activity_routes", None) is imported_routes:
            delattr(package, "activity_routes")
    else:
        sys.modules["app.api.routes.activity_routes"] = previous_routes
    if previous_context is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_context

from app.api.routes.activity_routes import _deny_unlinked_client


class CentralActivityAuthorizationTests(unittest.TestCase):
    def test_client_role_is_denied_and_internal_roles_remain_unchanged(self):
        with self.assertRaises(HTTPException) as error:
            _deny_unlinked_client({"role": "cliente"})
        self.assertEqual(error.exception.status_code, 403)
        for role in ("admin", "escritorio", "advogado", "juridico", None):
            with self.subTest(role=role):
                payload = {"role": role}
                self.assertIs(_deny_unlinked_client(payload), payload)

    def test_all_central_activity_routes_bind_the_client_guard(self):
        routes = [r for r in routes_module.router.routes if isinstance(r, APIRoute)]
        self.assertEqual(len(routes), 8)
        for route in routes:
            with self.subTest(path=route.path, methods=route.methods):
                self.assertIn(_deny_unlinked_client, {d.call for d in route.dependant.dependencies})


if __name__ == "__main__":
    unittest.main()
