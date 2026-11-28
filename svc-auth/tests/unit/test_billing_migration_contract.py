import re
import unittest
from pathlib import Path

from app.infrastructure.database.models.auth_models import Tenant


SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = SERVICE_ROOT.parent
MIGRATION_PATH = REPOSITORY_ROOT / "migrations" / "add_asaas_checkout_to_tenants.sql"
CENTRAL_MODEL_PATH = REPOSITORY_ROOT / "app" / "infrastructure" / "database" / "models.py"


class HostedCheckoutMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = MIGRATION_PATH.read_text(encoding="utf-8-sig")
        cls.central_model = CENTRAL_MODEL_PATH.read_text(encoding="utf-8-sig")

    def test_svc_auth_model_matches_nullable_mysql_column(self):
        column = Tenant.__table__.c.asaas_checkout_id
        self.assertEqual(column.type.length, 80)
        self.assertTrue(column.nullable)
        indexes = {index.name: tuple(col.name for col in index.columns) for index in Tenant.__table__.indexes}
        self.assertEqual(indexes.get("idx_tenants_asaas_checkout_id"), ("asaas_checkout_id",))

    def test_central_fallback_model_matches_nullable_column(self):
        match = re.search(
            r"asaas_checkout_id\s*=\s*Column\(\s*String\(\s*(\d+)\s*\)\s*,\s*nullable\s*=\s*(True|False)\s*\)",
            self.central_model,
        )
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), 80)
        self.assertEqual(match.group(2), "True")
        self.assertRegex(
            self.central_model,
            r"Index\(\s*['\"]idx_tenants_asaas_checkout_id['\"]\s*,\s*['\"]asaas_checkout_id['\"]\s*\)",
        )

    def test_migration_adds_nullable_column_and_lookup_index(self):
        self.assertRegex(
            self.migration,
            r"ALTER\s+TABLE\s+tenants\s+ADD\s+COLUMN\s+asaas_checkout_id\s+VARCHAR\(80\)\s+NULL\s*;",
        )
        self.assertRegex(
            self.migration,
            r"CREATE\s+INDEX\s+idx_tenants_asaas_checkout_id\s+ON\s+tenants\s*\(\s*asaas_checkout_id\s*\)\s*;",
        )


if __name__ == "__main__":
    unittest.main()
