import os
import sys
import types
import unittest
import uuid
from datetime import date, datetime, timedelta

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from app.infrastructure.database import models

legacy_context = types.ModuleType("app.legacy_context")
for name in (
    "Audiencia", "Cliente", "Documento", "Fase", "Honorario", "Intimacao", "Prazo", "Processo", "Usuario",
):
    setattr(legacy_context, name, getattr(models, name))
for name in ("AudienciaIn", "AudienciaUpdateIn", "IntimacaoIn", "IntimacaoUpdateIn", "ProcessoDeleteIn"):
    setattr(legacy_context, name, type(name, (BaseModel,), {}))
legacy_context.Depends = __import__("fastapi").Depends
legacy_context.HTTPException = HTTPException
legacy_context.KEALEX_DATABASE_URL = os.environ["KEALEX_DATABASE_URL"]
legacy_context.Session = Session
legacy_context._audiencia_to_dict = lambda row: row
legacy_context._intimacao_to_dict = lambda row: row
legacy_context._require_admin = lambda: None
legacy_context.datetime = datetime
legacy_context.get_db = lambda: None
legacy_context.make_url = make_url
legacy_context.uuid = uuid
legacy_context.verify_token = lambda: {}
previous_legacy_context = sys.modules.get("app.legacy_context")
previous_resource_routes = sys.modules.get("app.api.routes.resource_routes")
sys.modules["app.legacy_context"] = legacy_context

try:
    from app.api.routes.resource_routes import (
        create_cliente,
        create_documento,
        create_honorario,
        create_prazo,
        debug_fases,
        list_audiencias,
        list_intimacoes,
        financeiro_dashboard,
        list_clientes,
        list_documentos,
        get_documento,
        list_documentos_by_processo,
        update_documento,
        delete_documento,
        list_financeiro,
        list_prazos,
        list_usuarios,
        prazos_vencendo,
    )
finally:
    imported_resource_routes = sys.modules.get("app.api.routes.resource_routes")
    if previous_resource_routes is None:
        sys.modules.pop("app.api.routes.resource_routes", None)
        routes_package = sys.modules.get("app.api.routes")
        if routes_package and getattr(routes_package, "resource_routes", None) is imported_resource_routes:
            delattr(routes_package, "resource_routes")
    else:
        sys.modules["app.api.routes.resource_routes"] = previous_resource_routes
    if previous_legacy_context is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_legacy_context
from app.infrastructure.database.models import Audiencia, Base, Cliente, Documento, Fase, Honorario, Intimacao, Prazo, Processo


class CentralResourceAuthorizationTests(unittest.TestCase):
    def setUp(self):
        due_date = (date.today() + timedelta(days=1)).isoformat()
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[
            Cliente.__table__, Documento.__table__, Processo.__table__, Fase.__table__, Honorario.__table__, Prazo.__table__,
            Intimacao.__table__, Audiencia.__table__,
        ])
        self.db = Session(self.engine)
        self.db.execute(text(
            "CREATE TABLE kealex_stored_files (id VARCHAR(36) PRIMARY KEY, tenant_id VARCHAR(36) NOT NULL, "
            "uploaded_by_id VARCHAR(36) NOT NULL, process_id VARCHAR(36), size_bytes INTEGER NOT NULL, deleted_at DATETIME)"
        ))
        self.db.execute(text(
            "CREATE TABLE kealex_file_audit_events (id VARCHAR(36) PRIMARY KEY, tenant_id VARCHAR(36) NOT NULL, "
            "actor_id VARCHAR(36) NOT NULL, file_id VARCHAR(36), action VARCHAR(32) NOT NULL, "
            "occurred_at DATETIME NOT NULL)"
        ))
        self.file1 = str(uuid.uuid4())
        self.file2 = str(uuid.uuid4())
        self.file_deleted = str(uuid.uuid4())
        self.file_other_tenant = str(uuid.uuid4())
        self.db.execute(text(
            "INSERT INTO kealex_stored_files (id, tenant_id, uploaded_by_id, process_id, size_bytes, deleted_at) "
            "VALUES (:id, :tenant, :user, :process, :size, :deleted)"
        ), [
            {"id": self.file1, "tenant": "t1", "user": "lawyer1", "process": "p1", "size": 123, "deleted": None},
            {"id": self.file2, "tenant": "t1", "user": "lawyer2", "process": "p2", "size": 234, "deleted": None},
            {"id": self.file_deleted, "tenant": "t1", "user": "lawyer1", "process": "p1", "size": 345, "deleted": "2026-01-01"},
            {"id": self.file_other_tenant, "tenant": "t2", "user": "lawyer1", "process": "p3", "size": 456, "deleted": None},
        ])
        self.db.add_all([
            Cliente(id="c1", tenant_id="t1", advogado_id="lawyer1", nome="Client 1", email="c1@example.test"),
            Cliente(id="c2", tenant_id="t1", advogado_id="lawyer2", nome="Client 2", email="c2@example.test"),
            Processo(id="p1", tenant_id="t1", user_id="lawyer1", advogado_id="lawyer1", escritorio_id="office1",
                     numero="N1", titulo="Case 1", cliente_id="c1"),
            Processo(id="p2", tenant_id="t1", user_id="lawyer2", advogado_id="lawyer2", escritorio_id="office1",
                     numero="N2", titulo="Case 2", cliente_id="c2"),
            Processo(id="p3", tenant_id="t2", user_id="lawyer1", advogado_id="lawyer1", escritorio_id="office2",
                     numero="N3", titulo="Case 3", cliente_id="c1"),
            Processo(id="p4", tenant_id="t2", user_id="lawyer2", advogado_id="lawyer2", escritorio_id="office2",
                     numero="N4", titulo="Case 4", cliente_id="c2"),
            Processo(id="p5", tenant_id="t1", user_id="lawyer1", advogado_id="lawyer1", escritorio_id="office1",
                     numero="N5", titulo="Another owned case", cliente_id="c1"),
            Fase(id="phase1", processo_id="p1", label="Intake", ordem=0, status="ativa"),
            Honorario(id="h1", tenant_id="t1", user_id="lawyer1", processo_id="p1", cliente_id="c1",
                      descricao="Mine", valor_centavos=100),
            Honorario(id="h2", tenant_id="t1", user_id="lawyer2", processo_id="p2", cliente_id="c2",
                      descricao="Other", valor_centavos=200),
            Prazo(id="d1", tenant_id="t1", user_id="lawyer1", escritorio_id="office1", processo_id="p1",
                  titulo="Mine", data_vencimento=due_date),
            Prazo(id="d2", tenant_id="t1", user_id="lawyer2", escritorio_id="office1", processo_id="p2",
                  titulo="Other", data_vencimento=due_date),
            Prazo(id="d3", tenant_id="t2", user_id="lawyer2", escritorio_id="office2", processo_id="p4",
                  titulo="Other tenant", data_vencimento=due_date),
            Documento(id="doc1", tenant_id="t1", user_id="lawyer1", escritorio_id="office1", processo_id="p1",
                      nome="Mine", url_arquivo="private/doc1"),
            Documento(id="doc2", tenant_id="t1", user_id="lawyer2", escritorio_id="office1", processo_id="p2",
                      nome="Other", url_arquivo="private/doc2"),
            Intimacao(id="i1", tenant_id="t1", user_id="lawyer1", processo_id="p1", diario="D1",
                      data_publicacao="2026-01-01", conteudo="private"),
            Intimacao(id="i2", tenant_id="t1", user_id="lawyer2", processo_id="p2", diario="D2",
                      data_publicacao="2026-01-02", conteudo="private"),
            Audiencia(id="a1", tenant_id="t1", user_id="lawyer1", processo_id="p1", processo_titulo="Mine",
                      tipo="instrucao", data_hora="2026-02-01"),
            Audiencia(id="a2", tenant_id="t1", user_id="lawyer2", processo_id="p2", processo_titulo="Other",
                      tipo="instrucao", data_hora="2026-02-02"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @staticmethod
    def actor(role="advogado", tenant_id="t1", user_id="lawyer1"):
        return {"role": role, "tenant_id": tenant_id, "sub": user_id}

    def test_client_role_cannot_read_or_create_tenant_resources(self):
        payload = self.actor(role="cliente", user_id="client-login")
        for handler, kwargs in (
            (list_financeiro, {}),
            (financeiro_dashboard, {}),
            (list_prazos, {}),
            (list_clientes, {}),
            (list_documentos, {}),
            (list_intimacoes, {}),
            (list_audiencias, {}),
            (list_usuarios, {}),
            (create_cliente, {"body": {}}),
            (create_documento, {"body": {}}),
            (prazos_vencendo, {"body": {"dias": 7}}),
        ):
            with self.subTest(handler=handler.__name__), self.assertRaises(HTTPException) as error:
                handler(db=self.db, payload=payload, **kwargs)
            self.assertEqual(error.exception.status_code, 403)

    def test_lawyer_reads_only_process_owned_finance_and_deadlines(self):
        payload = self.actor()
        self.assertEqual([row["id"] for row in list_financeiro(db=self.db, payload=payload)], ["h1"])
        self.assertEqual([row["id"] for row in list_prazos(db=self.db, payload=payload)], ["d1"])
        self.assertEqual([row["id"] for row in prazos_vencendo(body={"dias": 7}, db=self.db, payload=payload)], ["d1"])
        self.assertEqual([row["id"] for row in list_clientes(db=self.db, payload=payload)], ["c1"])
        self.assertEqual([row["id"] for row in list_documentos(db=self.db, payload=payload)], ["doc1"])
        self.assertEqual([row.id for row in list_intimacoes(db=self.db, payload=payload)], ["i1"])
        self.assertEqual([row.id for row in list_audiencias(db=self.db, payload=payload)], ["a1"])
        self.assertEqual(financeiro_dashboard(db=self.db, payload=payload)["totalGeral"], 100)

    def test_central_process_diagnostics_deny_clients_and_hide_other_lawyers(self):
        with self.assertRaises(HTTPException) as denied:
            debug_fases("p1", db=self.db, payload=self.actor(role="cliente", user_id="client-login"))
        self.assertEqual(denied.exception.status_code, 403)
        own = debug_fases("p1", db=self.db, payload=self.actor())
        self.assertEqual(own["total_fases"], 1)
        with self.assertRaises(HTTPException) as hidden:
            debug_fases("p2", db=self.db, payload=self.actor())
        self.assertEqual(hidden.exception.status_code, 404)

    def test_document_creation_requires_owned_process_and_scopes_metadata_to_uploader(self):
        payload = self.actor()
        created = create_documento(
            {"processoId": "p1", "nome": "New", "urlArquivo": f"/v1/lex/arquivos/{self.file1}", "tamanhoBytes": 999},
            db=self.db,
            payload=payload,
        )
        self.assertEqual(created["nome"], "New")
        self.assertEqual(created["tamanhoBytes"], 123)
        self.assertEqual(created["tamanhoBytes"], 123)
        retry = create_documento(
            {"processoId": "p1", "nome": "New", "urlArquivo": f"/v1/lex/arquivos/{self.file1}"},
            db=self.db,
            payload=payload,
        )
        self.assertEqual(retry["id"], created["id"] )
        self.assertEqual(self.db.query(Documento).filter_by(stored_file_id=self.file1).count(), 1)
        self.assertEqual(sorted(row["id"] for row in list_documentos(db=self.db, payload=payload)), sorted(["doc1", created["id"]]))
        with self.assertRaises(HTTPException) as error:
            create_documento(
                {"processoId": "p2", "nome": "Other", "urlArquivo": "private/other"},
                db=self.db,
                payload=payload,
            )
        self.assertEqual(error.exception.status_code, 404)

    def test_admin_is_scoped_to_token_tenant(self):
        payload = self.actor(role="admin")
        self.assertEqual(sorted(row["id"] for row in list_financeiro(db=self.db, payload=payload)), ["h1", "h2"])
        self.assertEqual(sorted(row["id"] for row in list_prazos(db=self.db, payload=payload)), ["d1", "d2"])

    def test_finance_creation_validates_process_client_and_lawyer(self):
        payload = self.actor()
        authorized = create_honorario(
            {"processoId": "p1", "clienteId": "c1", "descricao": "New", "valorCentavos": 300},
            db=self.db,
            payload=payload,
        )
        self.assertEqual(authorized["descricao"], "New")
        for request in (
            {"processoId": "p2", "clienteId": "c2", "descricao": "Other", "valorCentavos": 100},
            {"processoId": "p1", "clienteId": "c2", "descricao": "Mismatch", "valorCentavos": 100},
            {"processoId": "p3", "clienteId": "c1", "descricao": "Cross tenant", "valorCentavos": 100},
        ):
            with self.subTest(request=request), self.assertRaises(HTTPException) as error:
                create_honorario(request, db=self.db, payload=payload)
            self.assertEqual(error.exception.status_code, 404)

    def test_document_creation_requires_private_file_owned_by_actor_and_process(self):
        payload = self.actor()
        requests = (
            ("https://cdn.example.test/file.pdf", "p1", 422),
            (f"/v1/lex/arquivos/{self.file2}", "p1", 404),
            (f"/v1/lex/arquivos/{self.file1}", "p5", 404),
            (f"/v1/lex/arquivos/{self.file_deleted}", "p1", 404),
            (f"/v1/lex/arquivos/{self.file_other_tenant}", "p1", 404),
        )
        for file_url, process_id, expected_status in requests:
            with self.subTest(file_url=file_url, process_id=process_id), self.assertRaises(HTTPException) as error:
                create_documento(
                    {"processoId": process_id, "nome": "Invalid", "urlArquivo": file_url},
                    db=self.db,
                    payload=payload,
                )
            self.assertEqual(error.exception.status_code, expected_status)

    def test_central_document_fallback_audits_link_list_access_update_and_unlink(self):
        payload = self.actor()
        created = create_documento(
            {"processoId": "p1", "nome": "Audited", "urlArquivo": f"/v1/lex/arquivos/{self.file1}"},
            db=self.db,
            payload=payload,
        )
        list_documentos(db=self.db, payload=payload)
        get_documento(types.SimpleNamespace(id=created["id"]), db=self.db, payload=payload)
        update_documento({"id": created["id"], "nome": "Audited updated"}, db=self.db, payload=payload)
        delete_documento(types.SimpleNamespace(id=created["id"]), db=self.db, payload=payload)

        events = self.db.execute(text(
            "SELECT tenant_id, actor_id, file_id, action FROM kealex_file_audit_events "
            "WHERE file_id = :file_id ORDER BY occurred_at, id"
        ), {"file_id": self.file1}).all()
        self.assertEqual(
            [(row.tenant_id, row.actor_id, row.file_id, row.action) for row in events],
            [
                ("t1", "lawyer1", self.file1, "link"),
                ("t1", "lawyer1", self.file1, "metadata_access"),
                ("t1", "lawyer1", self.file1, "metadata_update"),
                ("t1", "lawyer1", self.file1, "unlink"),
            ],
        )
        all_actions = self.db.execute(text(
            "SELECT action FROM kealex_file_audit_events WHERE tenant_id = :tenant AND actor_id = :actor "
            "ORDER BY occurred_at, id"
        ), {"tenant": "t1", "actor": "lawyer1"}).scalars().all()
        self.assertEqual(
            all_actions,
            ["link", "metadata_list", "metadata_access", "metadata_update", "unlink"],
        )

    def test_document_creation_fails_closed_when_storage_metadata_table_is_unavailable(self):
        self.db.execute(text("DROP TABLE kealex_stored_files"))
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            create_documento(
                {"processoId": "p1", "nome": "No metadata", "urlArquivo": f"/v1/lex/arquivos/{self.file1}"},
                db=self.db,
                payload=self.actor(),
            )
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual([row["id"] for row in list_documentos(db=self.db, payload=self.actor())], ["doc1"])

    def test_document_crud_fallback_is_owner_scoped_and_returns_complete_shape(self):
        payload = self.actor()
        document = get_documento(types.SimpleNamespace(id="doc1"), db=self.db, payload=payload)
        self.assertEqual(document["processoId"], "p1")
        self.assertEqual(document["urlArquivo"], "private/doc1")
        self.assertIn("createdAt", document)
        self.assertEqual([row["id"] for row in list_documentos_by_processo(
            {"processoId": "p1"}, db=self.db, payload=payload
        )], ["doc1"])
        for handler, kwargs in (
            (get_documento, {"body": types.SimpleNamespace(id="doc2")}),
            (update_documento, {"body": {"id": "doc2", "nome": "Hijack"}}),
            (delete_documento, {"body": types.SimpleNamespace(id="doc2")}),
        ):
            with self.subTest(handler=handler.__name__), self.assertRaises(HTTPException) as error:
                handler(db=self.db, payload=payload, **kwargs)
            self.assertEqual(error.exception.status_code, 404)

    def test_document_update_preserves_private_file_and_process_association(self):
        payload = self.actor()
        updated = update_documento(
            {"id": "doc1", "nome": "Renamed", "tipo": "contrato", "status": "aprovado"},
            db=self.db,
            payload=payload,
        )
        self.assertEqual((updated["nome"], updated["tipo"], updated["status"]), ("Renamed", "contrato", "aprovado"))
        self.assertEqual((updated["processoId"], updated["urlArquivo"]), ("p1", "private/doc1"))
        for request in (
            {"id": "doc1", "processoId": "p5", "nome": "Moved"},
            {"id": "doc1", "urlArquivo": "https://example.test/file", "nome": "External"},
            {"id": "doc1", "status": "unknown"},
            {"id": "doc1", "unexpected": True},
        ):
            with self.subTest(request=request), self.assertRaises(HTTPException):
                update_documento(request, db=self.db, payload=payload)
        persisted = get_documento(types.SimpleNamespace(id="doc1"), db=self.db, payload=payload)
        self.assertEqual((persisted["processoId"], persisted["urlArquivo"], persisted["nome"]),
                         ("p1", "private/doc1", "Renamed"))

    def test_document_delete_fallback_removes_only_owned_metadata(self):
        self.assertEqual(delete_documento(types.SimpleNamespace(id="doc1"), db=self.db, payload=self.actor()), {"ok": True})
        self.assertEqual([row["id"] for row in list_documentos(db=self.db, payload=self.actor())], [])
        self.assertEqual([row["id"] for row in list_documentos(db=self.db, payload=self.actor(user_id="lawyer2"))], ["doc2"])

    def test_deadline_creation_requires_owned_process(self):
        payload = self.actor()
        created = create_prazo(
            {"processoId": "p1", "titulo": "Due", "dataVencimento": "2099-12-02"},
            db=self.db,
            payload=payload,
        )
        self.assertEqual(created["titulo"], "Due")
        with self.assertRaises(HTTPException) as error:
            create_prazo(
                {"processoId": "p2", "titulo": "Other", "dataVencimento": "2099-12-02"},
                db=self.db,
                payload=payload,
            )
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
