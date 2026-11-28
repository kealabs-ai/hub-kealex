import os
import unittest

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.routes.financial_routes import (
    create_honorario,
    dashboard,
    delete_honorario,
    get_honorario,
    list_honorarios,
    update_honorario,
)
from app.api.schemas.honorario_schema import (
    HonorarioDeleteIn,
    HonorarioGetIn,
    HonorarioIn,
    HonorarioUpdate,
)
from app.domain.entities.honorario_status import StatusEnum
from app.infrastructure.database.models.honorario_model import Base, Honorario


class FinancialAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE processos (id TEXT PRIMARY KEY, tenant_id TEXT, advogado_id TEXT, "
                "escritorio_id TEXT, cliente_id TEXT, user_id TEXT)"
            ))
            connection.execute(text(
                "CREATE TABLE clientes (id TEXT PRIMARY KEY, tenant_id TEXT, advogado_id TEXT)"
            ))
            connection.execute(text(
                "INSERT INTO processos VALUES "
                "('p-a','tenant-a','lawyer-a','office-a','c-a','lawyer-a'), "
                "('p-other-lawyer','tenant-a','lawyer-b','office-a','c-b','lawyer-b'), "
                "('p-b','tenant-b','lawyer-b','office-b','c-b','lawyer-b')"
            ))
            connection.execute(text(
                "INSERT INTO clientes VALUES "
                "('c-a','tenant-a','lawyer-a'), ('c-b','tenant-a','lawyer-b'), "
                "('c-foreign','tenant-b','lawyer-b')"
            ))
        self.db = Session(self.engine)
        self.db.add_all([
            Honorario(id="h-a", tenant_id="tenant-a", user_id="lawyer-a", escritorio_id="office-a",
                      processo_id="p-a", cliente_id="c-a", advogado_id="lawyer-a", descricao="A",
                      valor_centavos=1000, data_vencimento="2026-12-01", status=StatusEnum.pendente),
            Honorario(id="h-other-lawyer", tenant_id="tenant-a", user_id="lawyer-b", escritorio_id="office-a",
                      processo_id="p-other-lawyer", cliente_id="c-b", advogado_id="lawyer-b", descricao="B",
                      valor_centavos=3000, data_vencimento="2026-12-01", status=StatusEnum.pago),
            Honorario(id="h-b", tenant_id="tenant-b", user_id="lawyer-b", escritorio_id="office-b",
                      processo_id="p-b", cliente_id="c-foreign", advogado_id="lawyer-b", descricao="C",
                      valor_centavos=9000, data_vencimento="2026-12-01", status=StatusEnum.vencido),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def payload(self, role="advogado", tenant_id="tenant-a", user_id="lawyer-a"):
        return {"role": role, "tenant_id": tenant_id, "sub": user_id}

    def test_lawyer_list_and_dashboard_are_own_process_scoped(self):
        rows = list_honorarios(self.db, self.payload())
        self.assertEqual([row["id"] for row in rows], ["h-a"])
        self.assertEqual(dashboard(self.db, self.payload())["totalGeral"], 1000)

    def test_admin_list_is_limited_to_claimed_tenant(self):
        rows = list_honorarios(self.db, self.payload(role="admin"))
        self.assertEqual({row["id"] for row in rows}, {"h-a", "h-other-lawyer"})

    def test_client_cannot_read_financial_records_without_client_login_link(self):
        with self.assertRaises(HTTPException) as error:
            list_honorarios(self.db, self.payload(role="cliente", user_id="client-login"))
        self.assertEqual(error.exception.status_code, 403)

    def test_lawyer_cannot_get_update_or_delete_another_lawyers_honorario(self):
        with self.assertRaises(HTTPException) as error:
            get_honorario(HonorarioGetIn(id="h-other-lawyer"), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        with self.assertRaises(HTTPException) as error:
            update_honorario(HonorarioUpdate(id="h-other-lawyer", valorCentavos=1), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        with self.assertRaises(HTTPException) as error:
            delete_honorario(HonorarioDeleteIn(id="h-other-lawyer"), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(self.db.get(Honorario, "h-other-lawyer").valor_centavos, 3000)

    def test_create_uses_authorized_process_relationships(self):
        body = HonorarioIn(
            processoId="p-a", clienteId="c-a", escritorioId="forged-office",
            descricao="Novo", valorCentavos=1500, dataVencimento="2026-12-15",
        )
        result = create_honorario(body, self.db, self.payload())
        stored = self.db.get(Honorario, result["id"])
        self.assertEqual(stored.escritorio_id, "office-a")
        self.assertEqual(stored.advogado_id, "lawyer-a")

    def test_create_rejects_foreign_process_client_and_another_lawyer(self):
        cases = [
            ("p-b", "c-foreign", "tenant-a"),
            ("p-a", "c-foreign", "tenant-a"),
            ("p-other-lawyer", "c-b", "tenant-a"),
            ("p-a", "c-b", "tenant-a"),
        ]
        for process_id, client_id, tenant_id in cases:
            with self.subTest(process=process_id, client=client_id), self.assertRaises(HTTPException) as error:
                create_honorario(
                    HonorarioIn(processoId=process_id, clienteId=client_id, valorCentavos=10,
                                dataVencimento="2026-12-15"),
                    self.db,
                    self.payload(tenant_id=tenant_id),
                )
            self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(self.db.query(Honorario).count(), 3)

    def test_client_role_cannot_create_a_honorario(self):
        with self.assertRaises(HTTPException) as error:
            create_honorario(
                HonorarioIn(processoId="p-a", clienteId="c-a", valorCentavos=100,
                            dataVencimento="2026-12-15"),
                self.db,
                self.payload(role="cliente", user_id="client-login"),
            )
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()