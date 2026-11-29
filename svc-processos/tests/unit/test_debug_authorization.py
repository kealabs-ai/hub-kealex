import os
import unittest

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.debug_routes import (
    _require_admin,
    debug_status_completo,
    debug_todas_fases,
    debug_todos_processos,
)
from app.domain.entities.process_status import StatusEnum
from app.infrastructure.database.models.processo_model import Base, Cliente, Fase, Processo


class DebugAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Cliente(id="client-a", tenant_id="tenant-a", advogado_id="lawyer-a", nome="A", email="a@example.test"),
            Cliente(id="client-b", tenant_id="tenant-b", advogado_id="lawyer-b", nome="B", email="b@example.test"),
            Processo(id="process-a", tenant_id="tenant-a", user_id="lawyer-a", numero="A-1", titulo="Case A", status=StatusEnum.ativo, advogado_id="lawyer-a", cliente_id="client-a"),
            Processo(id="process-b", tenant_id="tenant-b", user_id="lawyer-b", numero="B-1", titulo="Case B", status=StatusEnum.ativo, advogado_id="lawyer-b", cliente_id="client-b"),
            Fase(id="phase-a", processo_id="process-a", label="Protocolo", ordem=0, status="ativa"),
            Fase(id="phase-b", processo_id="process-b", label="Audiencia", ordem=0, status="ativa"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_only_admin_role_passes_the_debug_guard(self):
        self.assertEqual(_require_admin({"role": "admin", "tenant_id": "tenant-a"})["role"], "admin")
        for role in ("advogado", "cliente", "escritorio", "juridico"):
            with self.subTest(role=role), self.assertRaises(HTTPException) as error:
                _require_admin({"role": role, "tenant_id": "tenant-a"})
            self.assertEqual(error.exception.status_code, 403)

    def test_all_phases_debug_query_is_tenant_scoped(self):
        with self.assertLogs("app.api.routes.debug_routes", level="DEBUG") as captured:
            result = debug_todas_fases(self.db, {"role": "admin", "tenant_id": "tenant-a"})
        self.assertNotIn("process-a", " ".join(captured.output))
        self.assertEqual(result["total_fases"], 1)
        self.assertEqual([phase["id"] for phase in result["fases"]], ["phase-a"])

    def test_process_debug_queries_are_tenant_scoped(self):
        payload = {"role": "admin", "tenant_id": "tenant-a"}
        processes = debug_todos_processos(self.db, payload)
        status = debug_status_completo(self.db, payload)
        self.assertEqual(processes["total_processos"], 1)
        self.assertEqual([row["id"] for row in processes["processos"]], ["process-a"])
        self.assertEqual(status["resumo"]["total_fases"], 1)
        self.assertEqual([row["id"] for row in status["processos_com_fases"]], ["process-a"])


if __name__ == "__main__":
    unittest.main()