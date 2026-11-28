import os
import unittest
from unittest.mock import patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.process_routes import create_processo
from app.api.schemas.process_schema import ProcessoIn
from app.infrastructure.database.models.processo_model import Base, Cliente, Fase, ProcessClient, Processo


class ProcessCreationTransactionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(
            self.engine,
            tables=[Cliente.__table__, Processo.__table__, Fase.__table__, ProcessClient.__table__],
        )
        self.db = Session(self.engine)
        self.db.add(Cliente(
            id="client-1", tenant_id="tenant-1", advogado_id="lawyer-1",
            nome="Cliente de teste", email="client@example.test",
        ))
        self.db.commit()
        self.payload = {"role": "advogado", "tenant_id": "tenant-1", "sub": "lawyer-1"}
        self.body = ProcessoIn(numero="N-1", titulo="Processo de teste", clienteId="client-1")

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_process_client_link_and_default_phases_use_one_commit(self):
        original_commit = self.db.commit
        calls = 0

        def count_commit():
            nonlocal calls
            calls += 1
            return original_commit()

        with patch.object(self.db, "commit", side_effect=count_commit):
            result = create_processo(self.body, self.db, self.payload)

        self.assertEqual(calls, 1)
        self.assertTrue(result["id"])
        self.assertEqual(self.db.query(Processo).count(), 1)
        self.assertEqual(self.db.query(ProcessClient).count(), 1)
        self.assertEqual(self.db.query(Fase).filter_by(processo_id=result["id"]).count(), 7)

    def test_commit_failure_leaves_no_partial_process_links_or_phases(self):
        with patch.object(
            self.db, "commit", side_effect=RuntimeError("isolated commit failure")
        ) as commit_mock:
            with self.assertRaises(HTTPException) as error:
                create_processo(self.body, self.db, self.payload)

        self.assertEqual(commit_mock.call_count, 1)
        self.assertEqual(error.exception.status_code, 500)
        self.assertEqual(self.db.query(Processo).count(), 0)
        self.assertEqual(self.db.query(ProcessClient).count(), 0)
        self.assertEqual(self.db.query(Fase).count(), 0)


if __name__ == "__main__":
    unittest.main()
