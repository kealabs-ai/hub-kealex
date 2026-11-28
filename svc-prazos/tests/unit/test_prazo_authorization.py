import os
import unittest

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import Column, MetaData, String, Table, create_engine, text
from sqlalchemy.orm import Session

from app.api.routes.prazo_routes import _prazo_query, create_prazo, list_prazos
from app.api.schemas.prazo_schema import PrazoIn
from app.infrastructure.database.models.prazo_model import Base, Prazo


class PrazoAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        metadata = MetaData()
        self.processes = Table(
            "processos",
            metadata,
            Column("id", String, primary_key=True),
            Column("tenant_id", String, nullable=False),
            Column("advogado_id", String, nullable=False),
            Column("user_id", String, nullable=False),
            Column("escritorio_id", String),
        )
        metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.execute(text("""INSERT INTO processos
            (id, tenant_id, advogado_id, user_id, escritorio_id)
            VALUES ('p1', 't1', 'lawyer1', 'lawyer1', 'office1')"""))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_lawyer_lists_only_own_deadlines(self):
        self.db.add_all([
            Prazo(id="d1", tenant_id="t1", user_id="lawyer1", processo_id="p1",
                  advogado_id="lawyer1", titulo="Mine", data_vencimento="2026-12-01"),
            Prazo(id="d2", tenant_id="t1", user_id="lawyer2", processo_id="p2",
                  advogado_id="lawyer2", titulo="Other", data_vencimento="2026-12-01"),
        ])
        self.db.commit()
        result = list_prazos(db=self.db, payload={"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"})
        self.assertEqual([row["id"] for row in result], ["d1"])

    def test_client_is_denied(self):
        with self.assertRaises(HTTPException) as error:
            _prazo_query(self.db, {"role": "cliente", "tenant_id": "t1", "sub": "client1"})
        self.assertEqual(error.exception.status_code, 403)

    def test_lawyer_can_create_only_for_owned_process(self):
        payload = {"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"}
        body = PrazoIn(processoId="p1", titulo="Audiência", dataVencimento="2026-12-01")
        created = create_prazo(body=body, db=self.db, payload=payload)
        self.assertEqual(created["advogadoId"], "lawyer1")
        body_other = PrazoIn(processoId="p2", titulo="Outro", dataVencimento="2026-12-01")
        with self.assertRaises(HTTPException) as error:
            create_prazo(body=body_other, db=self.db, payload=payload)
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
