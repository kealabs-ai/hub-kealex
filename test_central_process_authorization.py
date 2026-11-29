import os
import sys
import types
import unittest
from typing import Optional
import uuid
from datetime import datetime

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from app.infrastructure.database import models
from app.application.use_cases.serialization import (
    _enrich_processos, _process_client_for_scope, _processo_to_dict,
)

legacy_context = types.ModuleType("app.legacy_context")
for name in ("Cliente", "Fase", "Processo"):
    setattr(legacy_context, name, getattr(models, name))
class ProcessoGetStub(BaseModel):
    id: str


class ProcessoUpdateStub(BaseModel):
    id: str
    titulo: Optional[str] = None


for name in ("ProcessoDeleteIn", "ProcessoIn"):
    setattr(legacy_context, name, type(name, (BaseModel,), {}))
legacy_context.ProcessoGetIn = ProcessoGetStub
legacy_context.ProcessoUpdate = ProcessoUpdateStub
legacy_context.Depends = __import__("fastapi").Depends
legacy_context.HTTPException = HTTPException
legacy_context.Session = Session
legacy_context._enrich_processos = _enrich_processos
legacy_context._processo_to_dict = _processo_to_dict
legacy_context.datetime = datetime
legacy_context.get_db = lambda: None
legacy_context.make_url = make_url
legacy_context.uuid = uuid
legacy_context.verify_token = lambda: {}
previous_legacy_context = sys.modules.get("app.legacy_context")
previous_process_routes = sys.modules.get("app.api.routes.process_routes")
sys.modules["app.legacy_context"] = legacy_context

try:
    from app.api.routes.process_routes import (
        _central_process_query, get_processo, list_processos, update_processo,
    )
finally:
    imported_process_routes = sys.modules.get("app.api.routes.process_routes")
    if previous_process_routes is None:
        sys.modules.pop("app.api.routes.process_routes", None)
        routes_package = sys.modules.get("app.api.routes")
        if routes_package and getattr(routes_package, "process_routes", None) is imported_process_routes:
            delattr(routes_package, "process_routes")
    else:
        sys.modules["app.api.routes.process_routes"] = previous_process_routes
    if previous_legacy_context is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_legacy_context

from app.infrastructure.database.models import Base, Processo


class CentralProcessAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[models.Cliente.__table__, Processo.__table__, models.Fase.__table__])
        self.db = Session(self.engine)
        self.db.add_all([
            models.Cliente(id="client-cross-tenant", tenant_id="t2", advogado_id="lawyer2",
                           nome="Cross tenant", email="cross@example.test"),
            models.Cliente(id="client-other-lawyer", tenant_id="t1", advogado_id="lawyer2",
                           nome="Other lawyer", email="other@example.test"),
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

    def test_client_role_cannot_list_processes_without_association(self):
        payload = {"role": "cliente", "tenant_id": "t1", "sub": "client1"}
        with self.assertRaises(HTTPException) as error:
            list_processos(self.db, payload)
        self.assertEqual(error.exception.status_code, 403)

    def test_lawyer_and_juridico_scopes_are_preserved(self):
        for role in ("advogado", "juridico"):
            with self.subTest(role=role):
                query = _central_process_query(
                    self.db, {"role": role, "tenant_id": "t1", "sub": "lawyer1"}
                )
                self.assertEqual([row.id for row in query.all()], ["p1", "p3"])

    def test_central_process_enrichment_never_returns_cross_scope_client_data(self):
        lawyer = {"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"}
        processes = self.db.query(Processo).filter(Processo.id.in_(["p1", "p3"])).all()
        enriched = {row["id"]: row for row in _enrich_processos(self.db, processes, lawyer)}

        self.assertIsNone(_process_client_for_scope(self.db, processes[0], lawyer))
        self.assertIsNone(enriched["p1"]["clienteNome"])
        self.assertIsNone(enriched["p1"]["clienteEmail"])
        self.assertIsNone(enriched["p3"]["clienteNome"])
        self.assertIsNone(enriched["p3"]["clienteEmail"])

        admin = {"role": "admin", "tenant_id": "t1", "sub": "admin1"}
        self.assertIsNone(_process_client_for_scope(self.db, processes[0], admin))

    def test_central_list_detail_and_update_routes_use_scoped_client_enrichment(self):
        lawyer = {"role": "advogado", "tenant_id": "t1", "sub": "lawyer1"}
        listed = {row["id"]: row for row in list_processos(self.db, lawyer)}
        detail = get_processo(ProcessoGetStub(id="p1"), self.db, lawyer)
        updated = update_processo(
            ProcessoUpdateStub(id="p3", titulo="Titulo atualizado"), self.db, lawyer
        )

        self.assertEqual(set(listed), {"p1", "p3"})
        self.assertIsNone(listed["p1"]["clienteEmail"])
        self.assertIsNone(listed["p3"]["clienteEmail"])
        self.assertIsNone(detail["clienteNome"])
        self.assertIsNone(detail["clienteEmail"])
        self.assertEqual(updated["titulo"], "Titulo atualizado")
        self.assertIsNone(updated["clienteEmail"])


if __name__ == "__main__":
    unittest.main()
