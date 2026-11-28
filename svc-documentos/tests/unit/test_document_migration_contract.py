import re
import unittest
from pathlib import Path

from sqlalchemy.dialects import mysql

from app.infrastructure.database.models.document_model import Documento


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_PATH = REPOSITORY_ROOT / "migrations" / "20261127_document_file_idempotency.sql"
UPLOADER_MIGRATION_PATH = REPOSITORY_ROOT / "migrations" / "20261127_document_uploader_scope.sql"
MIGRATION_PLAN_PATH = REPOSITORY_ROOT / "docs" / "kealex-2.0" / "MIGRATION_PLAN.md"
CANONICAL_FILE_PATH_PATTERN = (
    r"^/v1/lex/arquivos/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


class DocumentMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = MIGRATION_PATH.read_text(encoding="utf-8-sig")
        cls.uploader_migration = UPLOADER_MIGRATION_PATH.read_text(encoding="utf-8-sig")
        cls.plan = MIGRATION_PLAN_PATH.read_text(encoding="utf-8-sig")

    def test_backfill_matches_only_canonical_uuid_paths(self):
        migration_patterns = re.findall(
            r"url_arquivo\s+REGEXP\s+'([^']+)'", self.migration, re.IGNORECASE
        )
        plan_patterns = re.findall(
            r"url_arquivo\s+REGEXP\s+'([^']+)'", self.plan, re.IGNORECASE
        )
        self.assertEqual(migration_patterns, [CANONICAL_FILE_PATH_PATTERN])
        self.assertEqual(plan_patterns, [CANONICAL_FILE_PATH_PATTERN])
        self.assertRegex(
            self.migration,
            r"LOWER\(SUBSTRING\(url_arquivo,\s*18,\s*36\)\)",
        )

    def test_unique_index_matches_owner_and_process_scope(self):
        match = re.search(
            r"CREATE\s+UNIQUE\s+INDEX\s+uq_documento_stored_file_scope\s+"
            r"ON\s+documentos\s*\(([^)]+)\)",
            self.migration,
            re.IGNORECASE,
        )
        self.assertIsNotNone(match)
        columns = tuple(value.strip().lower() for value in match.group(1).split(","))
        self.assertEqual(
            columns,
            ("tenant_id", "uploadado_por_id", "processo_id", "stored_file_id"),
        )

    def test_optional_uploader_migration_is_additive_and_backfills_from_user(self):
        self.assertIn(
            "ADD COLUMN uploadado_por_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL",
            self.uploader_migration,
        )
        self.assertRegex(
            self.uploader_migration,
            r"UPDATE\s+documentos\s+SET\s+uploadado_por_id\s*=\s*user_id\s+"
            r"WHERE\s+uploadado_por_id\s+IS\s+NULL",
        )
        self.assertIn("information_schema confirms documentos.uploadado_por_id is absent", self.uploader_migration)


    def test_new_file_id_column_matches_mysql_orm_contract(self):
        column = Documento.__table__.c.stored_file_id
        mysql_type = column.type.dialect_impl(mysql.dialect())
        self.assertTrue(column.nullable)
        self.assertEqual(mysql_type.compile(dialect=mysql.dialect()), "CHAR(36) CHARACTER SET ascii COLLATE ascii_bin")
        self.assertEqual(mysql_type.charset, "ascii")
        self.assertEqual(mysql_type.collation, "ascii_bin")
        self.assertIn(
            "ADD COLUMN stored_file_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL AFTER url_arquivo",
            self.migration,
        )
if __name__ == "__main__":
    unittest.main()
