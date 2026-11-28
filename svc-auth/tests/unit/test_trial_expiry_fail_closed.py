import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")

from app.application.use_cases.check_tenant_access import check_tenant_access
from app.domain.exceptions import TenantAccessDenied


class TrialExpiryFailClosedTests(unittest.TestCase):
    def test_valid_trial_is_allowed(self):
        tenant = SimpleNamespace(ativo=True, plano="trial", trial_expires_at=datetime.utcnow() + timedelta(days=1))
        check_tenant_access(tenant, "advogado")

    def test_trial_without_expiration_is_denied(self):
        tenant = SimpleNamespace(ativo=True, plano="trial", trial_expires_at=None)
        with self.assertRaises(TenantAccessDenied):
            check_tenant_access(tenant, "advogado")


if __name__ == "__main__":
    unittest.main()
