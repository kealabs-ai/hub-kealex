import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit_test_only"
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")

from app.infrastructure.database import session


class DatabaseInitializationLoggingPrivacyTests(unittest.TestCase):
    def test_initialization_error_does_not_log_exception_text_or_traceback(self):
        sentinel = "db-password-or-sql-secret"
        with patch.object(session.Base.metadata, "create_all", side_effect=RuntimeError(sentinel)):
            with self.assertLogs(level="ERROR") as captured:
                with self.assertRaisesRegex(RuntimeError, "Database initialization failed") as raised:
                    session._init_db()

        output = "\n".join(captured.output)
        self.assertIn("RuntimeError", output)
        self.assertNotIn(sentinel, output)
        self.assertNotIn("Traceback", output)
        self.assertTrue(raised.exception.__suppress_context__)


if __name__ == "__main__":
    unittest.main()
