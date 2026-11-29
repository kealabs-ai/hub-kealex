import os
import unittest

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.process_routes import get_processo, list_processos
from app.api.schemas.process_schema import ProcessoGetIn
from app.application.use_cases.process_access import _scoped_process
from app.infrastructure.database.models.processo_model import Base, Cliente, Fase, Processo


class ProcessClientAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[Cliente.__table__, Processo.__table__, Fase.__table__])
        self.db = Session(self.engine)
        self.db.add_all([
            Cliente(id="client-cross-tenant", tenant_id="t2", advogado_id="lawyer2",
                    nome="Cross tenant", email="cross-tenant@example.test"),
            Cliente(id="client-other-lawyer", tenant_id="t1", advogado_id="lawyer2",
                    nome="Other lawyer", email="other-lawyer@example.test"),
            Processo(id="p1", tenant_id="t1", user_id="lawyer1", numero="N1", titulo="A",
                     advogado_id="lawyer1", cliente_id="client-cross-tenant"),
            Processo(id="p2", tenant_id="t1", user_id="lawyer2", numero="N2", titulo="B",
                     advogado_id="lawyer2", cliente_id="client2"),
            Processo(id="p3", tenant_id="t1", user_id="lawyer1", numero="N3", titulo="C",
                     advogado_id="lawyer1", cliente_id="client-other-lawyer"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_client_cannot_list_or_read_process_without_login_link_policy(self):
        payload = {"role": "cliente", "tenant_id": "t1", "sub": "client-login"}
        with self.assertRaises(HTTPException) as list_error:
            list_processos(self.db, payload)
        self.assertEqual(list_error.exception.status_code, 403)
        with self.assertRaises(HTTPException) as read_error:
            _scoped_process(self.db, "p1", payload)
        self.assertEqual(read_error.exception.status_code, 403)

    def test_lawyer_access_is_limited_to_owned_process(self):
        payload = {"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"}
        self.assertEqual(_scoped_process(self.db, "p1", payload).id, "p1")
        self.assertIsNone(_scoped_process(self.db, "p2", payload))

    def test_process_responses_do_not_enrich_from_another_tenant_or_lawyer(self):
        payload = {"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"}
        listed = {row["id"]: row for row in list_processos(self.db, payload)}
        detail_cross_tenant = get_processo(ProcessoGetIn(id="p1"), self.db, payload)
        detail_other_lawyer = get_processo(ProcessoGetIn(id="p3"), self.db, payload)

        self.assertIsNone(listed["p1"]["clienteNome"])
        self.assertIsNone(listed["p1"]["clienteEmail"])
        self.assertIsNone(listed["p3"]["clienteNome"])
        self.assertIsNone(detail_cross_tenant["clienteEmail"])
        self.assertIsNone(detail_other_lawyer["clienteEmail"])

        admin = {"role": "admin", "tenant_id": "t1", "sub": "admin1"}
        admin_detail = get_processo(ProcessoGetIn(id="p1"), self.db, admin)
        self.assertIsNone(admin_detail["clienteEmail"])


if __name__ == "__main__":
    unittest.main()
