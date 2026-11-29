import os
import sys
import unittest
from unittest.mock import patch

from run_sql_file import _migration_path, main, split_statements, validate_isolated_target


class MigrationRunnerSafetyTests(unittest.TestCase):
    def test_accepts_explicit_loopback_rehearsal_schema(self):
        target = validate_isolated_target("mysql+pymysql://runner:secret@localhost/kealex_rehearsal")
        self.assertEqual((target.host, target.database), ("localhost", "kealex_rehearsal"))

    def test_rejects_remote_or_shared_database_host(self):
        with self.assertRaisesRegex(ValueError, "loopback"):
            validate_isolated_target("mysql+pymysql://runner:secret@db.example.test/kealex_test")

    def test_rejects_schema_without_isolation_marker(self):
        with self.assertRaisesRegex(ValueError, "Database name"):
            validate_isolated_target("mysql+pymysql://runner:secret@localhost/kealex")

    def test_rejects_non_mysql_target(self):
        with self.assertRaisesRegex(ValueError, "Only a local MySQL"):
            validate_isolated_target("sqlite:///./kealex_test.db")

    def test_rejects_application_database_even_if_named_test(self):
        target = "mysql+pymysql://runner:secret@localhost/kealex_test"
        with self.assertRaisesRegex(ValueError, "must not match"):
            validate_isolated_target(target, "mysql+pymysql://app:other@localhost/kealex_test")

    def test_compares_application_target_across_mysql_driver_and_loopback_aliases(self):
        target = "mysql+pymysql://runner:secret@127.0.0.1/kealex_test"
        application = "mysql://app:other@localhost:3306/KEALEX_TEST"
        with self.assertRaisesRegex(ValueError, "must not match"):
            validate_isolated_target(target, application)

    def test_only_accepts_migrations_directory_files(self):
        path = _migration_path("migrations/create_kealex_file_metadata.sql")
        self.assertEqual(path.name, "create_kealex_file_metadata.sql")
        for invalid_path in ("run_sql_file.py", "../.env", "migrations/missing.sql"):
            with self.subTest(path=invalid_path), self.assertRaises(ValueError):
                _migration_path(invalid_path)

    def test_sql_splitter_preserves_quoted_semicolons_and_skips_comments(self):
        self.assertEqual(
            split_statements("-- note\nINSERT INTO test_table (value) VALUES ('a;b'); # end\nSELECT 1;"),
            ["INSERT INTO test_table (value) VALUES ('a;b')", "SELECT 1"],
        )

    def test_cli_does_not_fall_back_to_application_url_or_dotenv(self):
        with patch.dict(os.environ, {"KEALEX_DATABASE_URL": "mysql+pymysql://app:secret@localhost/kealex_test"}, clear=True):
            with patch.object(sys, "argv", ["run_sql_file.py", "migrations/create_kealex_file_metadata.sql", "--confirm-isolated"]):
                with self.assertRaisesRegex(SystemExit, "KEALEX_ISOLATED_MIGRATION_DATABASE_URL"):
                    main()


if __name__ == "__main__":
    unittest.main()
