import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")
os.environ.setdefault("KEALEX_DATABASE_URL", "sqlite://")

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.security.jwt_provider import verify_checkout_token, verify_token


class PreRegisterTokenScopeTests(unittest.TestCase):
    def setUp(self):
        claims = {
            "sub": "user-1", "tenant_id": "tenant-1", "role": "advogado",
            "pre": True, "exp": datetime.utcnow() + timedelta(minutes=5),
        }
        encoded = jwt.encode(claims, KEALEX_SECRET_KEY, algorithm=ALGORITHM)
        self.credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=encoded)

    def test_generic_authentication_rejects_pre_register_token(self):
        with self.assertRaises(HTTPException) as error:
            verify_token(self.credentials)
        self.assertEqual(error.exception.status_code, 403)

    def test_checkout_authentication_accepts_pre_register_token(self):
        payload = verify_checkout_token(self.credentials)
        self.assertTrue(payload["pre"])
        self.assertEqual(payload["tenant_id"], "tenant-1")


if __name__ == "__main__":
    unittest.main()
