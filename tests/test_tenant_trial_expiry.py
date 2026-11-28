import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.infrastructure.security.tenant_access import enforce_active_tenant


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class TrialExpiryPolicyTests(unittest.TestCase):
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

    def test_active_trial_with_expiration_is_allowed(self):
        payload = {"tenant_id": "valid", "sub": "user-1", "role": "advogado"}
        self.assertEqual(enforce_active_tenant(payload, self.db), payload)

    def test_trial_without_expiration_is_denied(self):
        with self.assertRaises(HTTPException) as error:
            enforce_active_tenant({"tenant_id": "missing", "sub": "user-1", "role": "advogado"}, self.db)
        self.assertEqual(error.exception.status_code, 403)

    def test_all_copied_tenant_guards_fail_closed_for_null_trial_expiry(self):
        guard_files = [REPOSITORY_ROOT / "app/infrastructure/security/tenant_access.py"]
        for service in REPOSITORY_ROOT.glob("svc-*"):
            guard_files.extend(service.glob("app/infrastructure/security/tenant_access.py"))
        for path in guard_files:
            with self.subTest(path=path.relative_to(REPOSITORY_ROOT)):
                self.assertIn(
                    'trial_expires_at = _as_datetime(row["trial_expires_at"])',
                    path.read_text(encoding="utf-8"),
                )
                self.assertIn("if not trial_expires_at or now >= trial_expires_at:", path.read_text(encoding="utf-8"))

        auth_policy = REPOSITORY_ROOT / "svc-auth/app/application/use_cases/check_tenant_access.py"
        self.assertIn(
            "if not tenant.trial_expires_at or datetime.utcnow() >= tenant.trial_expires_at:",
            auth_policy.read_text(encoding="utf-8"),
        )
        billing_status = (REPOSITORY_ROOT / "svc-auth/app/api/routes/billing_routes.py").read_text(encoding="utf-8")
        self.assertIn("trial_expired = not tenant.trial_expires_at or tenant.trial_expires_at <= now", billing_status)
        central_status = (REPOSITORY_ROOT / "app/api/routes/auth_routes.py").read_text(encoding="utf-8")
        self.assertIn('"trial_expired" if not tenant.trial_expires_at or tenant.trial_expires_at <= now', central_status)
        office_creation = (REPOSITORY_ROOT / "svc-escritorios/app/api/routes/office_routes.py").read_text(encoding="utf-8")
        self.assertIn("if expires_at is None or expires_at < datetime.utcnow():", office_creation)
        migration = REPOSITORY_ROOT / "migrations/20261127_trial_expiry_fail_closed.sql"
        sql = migration.read_text(encoding="utf-8")
        self.assertIn("WHERE plano = 'trial'", sql)
        self.assertIn("AND trial_expires_at IS NULL", sql)
        self.assertIn("DATE_ADD(COALESCE(trial_started_at, created_at), INTERVAL 7 DAY)", sql)
        integrations_jwt = (REPOSITORY_ROOT / "svc-integracoes/app/infrastructure/security/jwt_provider.py").read_text(encoding="utf-8")
        self.assertIn('trial_expires_at = _as_datetime(row["trial_expires_at"])', integrations_jwt)
        self.assertIn("if not trial_expires_at or now >= trial_expires_at:", integrations_jwt)


if __name__ == "__main__":
    unittest.main()
