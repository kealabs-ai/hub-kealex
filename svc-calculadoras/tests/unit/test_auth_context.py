import unittest
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from jose import jwt

os.environ["KEALEX_DATABASE_URL"] = "sqlite:///./unit_test.db"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-secret"

from app.api.routes.calculation_routes import _validate_resource_scope
from app.api.dependencies import auth_guard, require_permission
from app.infrastructure.database.session import get_db

from app.infrastructure.security.request_context import (
    attach_auth_context,
    assert_permission,
    decode_jwt_token,
    validate_internal_service_key,
)


class ActiveTenantDatabase:
    def execute(self, _statement, _params):
        class Result:
            def mappings(self):
                return self

            def first(self):
                return {
                    "ativo": True,
                    "plano": "trial",
                    "trial_expires_at": datetime.utcnow() + timedelta(days=1),
                    "subscription_status": "active",
                    "subscription_expires_at": None,
                }
        return Result()


def _test_db():
    return ActiveTenantDatabase()


auth_test_app = FastAPI()
auth_test_app.dependency_overrides[get_db] = _test_db


@auth_test_app.get("/protected")
def protected(request: Request, payload=Depends(auth_guard)):
    return {"tenant_id": payload["tenant_id"], "user_id": request.state.auth.userId}


@auth_test_app.get("/calculations/write")
def protected_write(payload=Depends(require_permission("calculadoras:write"))):
    return {"ok": True}


class AuthContextTests(unittest.TestCase):
    def setUp(self):
        self.secret = "unit-test-secret"

    def token(self, exp):
        return jwt.encode({"sub": "user-1", "tenant_id": "tenant-1", "role": "advogado", "exp": exp}, self.secret, algorithm="HS256")

    def test_decodes_current_signed_jwt_claims(self):
        exp = datetime.now(timezone.utc) + timedelta(minutes=5)
        payload = decode_jwt_token(self.token(exp), self.secret, ["HS256"])
        self.assertEqual(payload["sub"], "user-1")
        self.assertEqual(payload["tenant_id"], "tenant-1")

    def test_expired_or_invalid_jwt_returns_401(self):
        expired = self.token(datetime.now(timezone.utc) - timedelta(seconds=5))
        for candidate in (expired, "not-a-jwt"):
            with self.subTest(candidate=candidate[:8]), self.assertRaises(HTTPException) as raised:
                decode_jwt_token(candidate, self.secret, ["HS256"])
            self.assertEqual(raised.exception.status_code, 401)

    def test_http_guard_returns_401_for_missing_invalid_and_expired_tokens(self):
        client = TestClient(auth_test_app)
        expired = self.token(datetime.now(timezone.utc) - timedelta(seconds=5))
        self.assertEqual(client.get("/protected").status_code, 401)
        self.assertEqual(client.get("/protected", headers={"Authorization": "Bearer invalid"}).status_code, 401)
        self.assertEqual(client.get("/protected", headers={"Authorization": f"Bearer {expired}"}).status_code, 401)

    def test_http_guard_accepts_current_jwt_and_permission_guard_returns_403(self):
        client = TestClient(auth_test_app)
        exp = datetime.now(timezone.utc) + timedelta(minutes=5)
        token = jwt.encode({"sub": "juridico-1", "tenant_id": "tenant-1", "role": "juridico", "exp": exp}, self.secret, algorithm="HS256")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/protected", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"tenant_id": "tenant-1", "user_id": "juridico-1"})
        self.assertEqual(client.get("/calculations/write", headers=headers).status_code, 403)

    def test_context_takes_tenant_only_from_verified_claims(self):
        request = SimpleNamespace(
            state=SimpleNamespace(request_id="request-1", correlation_id="trace-1"),
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"user-agent": "unit-test"},
        )
        enriched = attach_auth_context(request, {"sub": "user-1", "tenant_id": "tenant-from-jwt", "role": "advogado"})
        self.assertEqual(request.state.auth.tenantId, "tenant-from-jwt")
        self.assertEqual(enriched["tenant_id"], "tenant-from-jwt")
        self.assertEqual(request.state.auth.requestId, "request-1")

    def test_role_permissions_allow_and_deny_actions(self):
        request = SimpleNamespace(state=SimpleNamespace(), client=None, headers={})
        attach_auth_context(request, {"sub": "lawyer", "tenant_id": "tenant-1", "role": "advogado"})
        assert_permission(request.state.auth, "calculadoras:execute")
        with self.assertRaises(HTTPException) as raised:
            assert_permission(request.state.auth, "usuarios:write")
        self.assertEqual(raised.exception.status_code, 403)

    def test_internal_key_comparison_fails_closed(self):
        self.assertTrue(validate_internal_service_key("secret", "secret"))
        self.assertFalse(validate_internal_service_key("wrong", "secret"))
        self.assertFalse(validate_internal_service_key("secret", None))

    def test_foreign_process_is_not_resolved_outside_authenticated_tenant(self):
        class FakeResult:
            def first(self):
                return None

        class FakeDatabase:
            statement = ""
            params = {}

            def execute(self, statement, params):
                self.statement = str(statement)
                self.params = params
                return FakeResult()

        db = FakeDatabase()
        with self.assertRaises(HTTPException) as raised:
            _validate_resource_scope(
                db,
                process_id="another-tenants-process",
                client_id=None,
                payload={"tenant_id": "tenant-from-jwt", "role": "juridico", "sub": "user-1"},
            )
        self.assertEqual(raised.exception.status_code, 404)
        self.assertIn("tenant_id = :tenant_id", db.statement)
        self.assertEqual(db.params["tenant_id"], "tenant-from-jwt")


if __name__ == "__main__":
    unittest.main()
