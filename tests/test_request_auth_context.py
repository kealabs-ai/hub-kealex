import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import HTTPException
from jose import jwt

from app.infrastructure.security.request_context import (
    attach_auth_context,
    decode_jwt_token,
    require_permission,
    validate_internal_service_key,
)


class RequestAuthContextTests(unittest.TestCase):
    def setUp(self):
        self.secret = "unit-test-secret"

    def token(self, exp):
        return jwt.encode({"sub": "user-1", "tenant_id": "tenant-claim", "role": "advogado", "exp": exp}, self.secret, algorithm="HS256")

    def test_valid_jwt_and_tenant_context(self):
        payload = decode_jwt_token(self.token(datetime.now(timezone.utc) + timedelta(minutes=5)), self.secret, ["HS256"])
        request = SimpleNamespace(
            state=SimpleNamespace(request_id="request-1", correlation_id="trace-1"),
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"user-agent": "test-agent"},
        )
        attach_auth_context(request, payload)
        self.assertEqual(request.state.auth.userId, "user-1")
        self.assertEqual(request.state.auth.tenantId, "tenant-claim")
        self.assertIn("processos:read", request.state.auth.permissions)
        self.assertEqual(request.state.auth.requestId, "request-1")

    def test_expired_and_invalid_jwt_return_401(self):
        for token in (self.token(datetime.now(timezone.utc) - timedelta(seconds=5)), "invalid"):
            with self.subTest(token=token[:8]), self.assertRaises(HTTPException) as raised:
                decode_jwt_token(token, self.secret, ["HS256"])
            self.assertEqual(raised.exception.status_code, 401)

    def test_permission_checks_and_internal_key_validation(self):
        self.assertTrue(require_permission({"permissions": ["*:*"]}, "financeiro:write"))
        self.assertFalse(require_permission({"permissions": ["processos:read"]}, "financeiro:write"))
        self.assertTrue(validate_internal_service_key("internal-test", "internal-test"))
        self.assertFalse(validate_internal_service_key("wrong", "internal-test"))
        self.assertFalse(validate_internal_service_key("internal-test", None))


if __name__ == "__main__":
    unittest.main()
