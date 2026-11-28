import re
import unittest
from pathlib import Path

from sqlalchemy.dialects import mysql

from app.infrastructure.database.models import Base


SERVICE_ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = SERVICE_ROOT.parent / "migrations" / "create_kealex_file_metadata.sql"


class FileMetadataMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = MIGRATION_PATH.resolve().read_text(encoding="utf-8-sig")

    def test_migration_tables_columns_types_and_nullability_match_mysql_models(self):
        for table in Base.metadata.sorted_tables:
            with self.subTest(table=table.name):
                match = re.search(
                    rf"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+{re.escape(table.name)}\s*\((.*?)\)\s*ENGINE\s*=\s*InnoDB\s+DEFAULT\s+CHARSET\s*=\s*utf8mb4\s*;",
                    self.migration,
                    re.IGNORECASE | re.DOTALL,
                )
                self.assertIsNotNone(match, f"Missing InnoDB/utf8mb4 table definition for {table.name}")
                body = match.group(1)
                declarations = {}
                for line in body.splitlines():
                    column_match = re.match(
                        r"\s*([a-z_][a-z0-9_]*)\s+([A-Z]+(?:\(\d+(?:,\s*\d+)?\))?)\s+(.*?)(?:,)?\s*$",
                        line,
                        re.IGNORECASE,
                    )
                    if column_match and column_match.group(1).lower() not in {
                        "index", "key", "constraint", "unique"
                    }:
                        declarations[column_match.group(1).lower()] = (
                            column_match.group(2).upper().replace(" ", ""),
                            column_match.group(3).upper(),
                        )

                self.assertEqual(set(declarations), {column.name for column in table.columns})
                for column in table.columns:
                    actual_type, actual_constraints = declarations[column.name]
                    expected_type = column.type.compile(dialect=mysql.dialect()).upper().replace(" ", "")
                    if expected_type == "INTEGER":
                        expected_type = "INT"
                    self.assertEqual(actual_type, expected_type, column.name)
                    self.assertIn("NOT NULL" if not column.nullable else "NULL", actual_constraints, column.name)

    def test_migration_indexes_match_mysql_models(self):
        for table in Base.metadata.sorted_tables:
            with self.subTest(table=table.name):
                match = re.search(
                    rf"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+{re.escape(table.name)}\s*\((.*?)\)\s*ENGINE\s*=\s*InnoDB",
                    self.migration,
                    re.IGNORECASE | re.DOTALL,
                )
                self.assertIsNotNone(match)
                body = match.group(1)
                declared_indexes = {
                    index_match.group(2): (
                        tuple(part.strip().lower() for part in index_match.group(3).split(",")),
                        index_match.group(1).strip().upper().startswith("UNIQUE"),
                    )
                    for index_match in re.finditer(
                        r"\b((?:UNIQUE\s+)?INDEX)\s+([a-z_][a-z0-9_]*)\s*\(([^)]+)\)",
                        body,
                        re.IGNORECASE,
                    )
                }
                model_indexes = {
                    index.name: (tuple(column.name for column in index.columns), index.unique is True)
                    for index in table.indexes
                }
                self.assertEqual(declared_indexes, model_indexes)


if __name__ == "__main__":
    unittest.main()
