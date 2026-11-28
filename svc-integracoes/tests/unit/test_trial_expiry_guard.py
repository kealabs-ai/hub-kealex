import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "integrations-trial-unit-secret")

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.infrastructure.security.jwt_provider import ALGORITHM, KEALEX_SECRET_KEY, verify_token


class IntegrationTrialExpiryGuardTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE tenants (id TEXT PRIMARY KEY, ativo BOOLEAN NOT NULL, plano TEXT NOT NULL, "
                "trial_expires_at DATETIME NULL, subscription_status TEXT NULL, subscription_expires_at DATETIME NULL)"
            ))
            connection.execute(text(
                "INSERT INTO tenants VALUES ('valid', 1, 'trial', :expires, NULL, NULL), "
                "('missing', 1, 'trial', NULL, NULL, NULL)"
            ), {"expires": datetime.utcnow() + timedelta(days=1)})
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def credentials(self, tenant_id):
        token = jwt.encode(
            {"tenant_id": tenant_id, "sub": "user-1", "role": "advogado"},
            KEALEX_SECRET_KEY,
            algorithm=ALGORITHM,
        )
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    def test_active_dated_trial_is_allowed(self):
        payload = verify_token(self.credentials("valid"), self.db)
        self.assertEqual(payload["tenant_id"], "valid")

    def test_trial_without_expiration_is_denied(self):
        with self.assertRaises(HTTPException) as error:
            verify_token(self.credentials("missing"), self.db)
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
