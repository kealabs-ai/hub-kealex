import os
import unittest
from uuid import uuid4
from unittest.mock import patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routes.document_routes import _document_query, _process_for_upload, by_processo, create_doc, delete_doc, get_doc, list_docs, update_doc
from app.api.schemas.document_schema import DocumentoByProcessoIn, DocumentoDeleteIn, DocumentoGetIn, DocumentoIn, DocumentoUpdate
from app.domain.entities.document import StatusEnum, TipoEnum
from app.infrastructure.database.models.document_model import Base, Documento


class DocumentScopeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE processos (id TEXT PRIMARY KEY, tenant_id TEXT, "
                "escritorio_id TEXT, advogado_id TEXT, user_id TEXT)"
            ))
            connection.execute(text(
                "CREATE TABLE kealex_stored_files (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, "
                "uploaded_by_id TEXT NOT NULL, process_id TEXT, size_bytes INTEGER NOT NULL, deleted_at DATETIME)"
            ))
            connection.execute(text(
                "CREATE TABLE kealex_file_audit_events (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, "
                "actor_id TEXT NOT NULL, file_id TEXT, action TEXT NOT NULL, occurred_at DATETIME NOT NULL)"
            ))
            connection.execute(text(
                "INSERT INTO processos VALUES "
                "('process-a','tenant-a','office-a','lawyer-a','lawyer-a'), "
                "('process-other-lawyer','tenant-a','office-a','lawyer-b','lawyer-b'), "
                "('process-b','tenant-b','office-b','lawyer-b','lawyer-b'), "
                "('process-a2','tenant-a','office-a','lawyer-a','lawyer-a')"
            ))
        self.file_owned = str(uuid4())
        self.file_other_owner = str(uuid4())
        self.file_wrong_process = str(uuid4())
        self.file_deleted = str(uuid4())
        with self.engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO kealex_stored_files (id, tenant_id, uploaded_by_id, process_id, size_bytes, deleted_at) VALUES "
                "(:owned, 'tenant-a', 'lawyer-a', 'process-a', 25, NULL), "
                "(:other, 'tenant-a', 'lawyer-b', 'process-other-lawyer', 26, NULL), "
                "(:wrong_process, 'tenant-a', 'lawyer-a', 'process-a', 27, NULL), "
                "(:deleted, 'tenant-a', 'lawyer-a', 'process-a', 28, '2026-01-01')"
            ), {
                "owned": self.file_owned,
                "other": self.file_other_owner,
                "wrong_process": self.file_wrong_process,
                "deleted": self.file_deleted,
            })
        self.db = Session(self.engine)
        self.db.add_all([
            Documento(id="doc-a", tenant_id="tenant-a", user_id="lawyer-a", escritorio_id="office-a",
                      processo_id="process-a", uploadado_por_id="lawyer-a", nome="A.pdf",
                      tipo=TipoEnum.peticao, url_arquivo="/v1/lex/arquivos/file-a", tamanho_bytes=10,
                      status=StatusEnum.pendente),
            Documento(id="doc-b", tenant_id="tenant-a", user_id="lawyer-b", escritorio_id="office-a",
                      processo_id="process-other-lawyer", uploadado_por_id="lawyer-b", nome="B.pdf",
                      tipo=TipoEnum.peticao, url_arquivo="/v1/lex/arquivos/file-b", tamanho_bytes=10,
                      status=StatusEnum.pendente),
            Documento(id="doc-c", tenant_id="tenant-b", user_id="lawyer-b", escritorio_id="office-b",
                      processo_id="process-b", uploadado_por_id="lawyer-b", nome="C.pdf",
                      tipo=TipoEnum.peticao, url_arquivo="/v1/lex/arquivos/file-c", tamanho_bytes=10,
                      status=StatusEnum.pendente),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def payload(self, role="advogado", tenant_id="tenant-a", user_id="lawyer-a"):
        return {"role": role, "tenant_id": tenant_id, "sub": user_id}

    def test_list_query_returns_only_callers_metadata(self):
        rows = _document_query(self.db, self.payload()).all()
        self.assertEqual([row.id for row in rows], ["doc-a"])

    def test_metadata_reads_and_updates_are_audited(self):
        list_docs(self.db, self.payload())
        by_processo(DocumentoByProcessoIn(processoId="process-a"), self.db, self.payload())
        get_doc(DocumentoGetIn(id="doc-a"), self.db, self.payload())
        update_doc(DocumentoUpdate(id="doc-a", nome="renamed.pdf"), self.db, self.payload())

        actions = self.db.execute(text(
            "SELECT action FROM kealex_file_audit_events WHERE tenant_id = :tenant AND actor_id = :actor"
        ), {"tenant": "tenant-a", "actor": "lawyer-a"}).scalars().all()
        self.assertEqual(actions, ["metadata_list", "metadata_list", "metadata_access", "metadata_update"])

    def test_get_hides_another_users_metadata(self):
        with self.assertRaises(HTTPException) as error:
            get_doc(DocumentoGetIn(id="doc-b"), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)

    def test_update_hides_another_users_metadata(self):
        with self.assertRaises(HTTPException) as error:
            update_doc(DocumentoUpdate(id="doc-b", nome="alterado.pdf"), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        self.db.expire_all()
        self.assertEqual(self.db.get(Documento, "doc-b").nome, "B.pdf")

    def test_delete_hides_another_users_metadata(self):
        with self.assertRaises(HTTPException) as error:
            delete_doc(DocumentoDeleteIn(id="doc-b"), self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        self.assertIsNotNone(self.db.get(Documento, "doc-b"))

    def test_lawyer_upload_requires_own_process(self):
        row = _process_for_upload(self.db, "process-a", self.payload())
        self.assertEqual(row.id, "process-a")
        with self.assertRaises(HTTPException) as error:
            _process_for_upload(self.db, "process-other-lawyer", self.payload())
        self.assertEqual(error.exception.status_code, 404)

    def test_upload_rejects_cross_tenant_process_and_client_role(self):
        with self.assertRaises(HTTPException) as error:
            _process_for_upload(self.db, "process-b", self.payload())
        self.assertEqual(error.exception.status_code, 404)
        with self.assertRaises(HTTPException) as error:
            _process_for_upload(self.db, "process-a", self.payload(role="cliente"))
        self.assertEqual(error.exception.status_code, 403)

    def test_client_role_cannot_read_or_mutate_document_metadata(self):
        client_payload = self.payload(role="cliente")
        operations = (
            lambda: list_docs(self.db, client_payload),
            lambda: by_processo(DocumentoByProcessoIn(processoId="process-a"), self.db, client_payload),
            lambda: get_doc(DocumentoGetIn(id="doc-a"), self.db, client_payload),
            lambda: update_doc(DocumentoUpdate(id="doc-a", nome="changed.pdf"), self.db, client_payload),
            lambda: delete_doc(DocumentoDeleteIn(id="doc-a"), self.db, client_payload),
        )
        for operation in operations:
            with self.subTest(operation=operation):
                with self.assertRaises(HTTPException) as error:
                    operation()
                self.assertEqual(error.exception.status_code, 403)

        self.db.expire_all()
        self.assertEqual(self.db.get(Documento, "doc-a").nome, "A.pdf")

    def test_admin_process_access_is_still_limited_to_claimed_tenant(self):
        row = _process_for_upload(self.db, "process-a", self.payload(role="admin"))
        self.assertEqual(row.id, "process-a")
        with self.assertRaises(HTTPException) as error:
            _process_for_upload(self.db, "process-b", self.payload(role="admin"))
        self.assertEqual(error.exception.status_code, 404)


    def test_create_persists_metadata_for_owned_process(self):
        body = DocumentoIn(
            processoId="process-a", nome="novo.pdf", tipo="peticao",
            urlArquivo=f"/v1/lex/arquivos/{self.file_owned}", tamanhoBytes=999,
        )
        result = create_doc(body, self.db, self.payload())
        self.assertEqual(result["uploadadoPorId"], "lawyer-a")
        self.assertEqual(result["tenantId"], "tenant-a")
        self.assertEqual(result["tamanhoBytes"], 25)
        event = self.db.execute(text(
            "SELECT tenant_id, actor_id, file_id, action FROM kealex_file_audit_events"
        )).one()
        self.assertEqual(tuple(event), ("tenant-a", "lawyer-a", self.file_owned, "link"))

    def test_delete_metadata_audits_unlink_without_deleting_stored_bytes(self):
        linked = Documento(
            id="doc-linked", tenant_id="tenant-a", user_id="lawyer-a", escritorio_id="office-a",
            processo_id="process-a", uploadado_por_id="lawyer-a", nome="linked.pdf",
            tipo=TipoEnum.peticao, url_arquivo=f"/v1/lex/arquivos/{self.file_owned}",
            stored_file_id=self.file_owned, tamanho_bytes=25,
        )
        self.db.add(linked)
        self.db.commit()

        delete_doc(DocumentoDeleteIn(id="doc-linked"), self.db, self.payload())

        event = self.db.execute(text(
            "SELECT tenant_id, actor_id, file_id, action FROM kealex_file_audit_events"
        )).one()
        self.assertEqual(tuple(event), ("tenant-a", "lawyer-a", self.file_owned, "unlink"))
        stored_file = self.db.execute(text(
            "SELECT id FROM kealex_stored_files WHERE id = :file_id"
        ), {"file_id": self.file_owned}).first()
        self.assertIsNotNone(stored_file)

    def test_create_retry_returns_existing_metadata_without_duplicate(self):
        body = DocumentoIn(
            processoId="process-a", nome="novo.pdf", tipo="peticao",
            urlArquivo=f"/v1/lex/arquivos/{self.file_owned}", tamanhoBytes=25,
        )
        first = create_doc(body, self.db, self.payload())
        retry = create_doc(body, self.db, self.payload())
        self.assertEqual(retry["id"], first["id"])
        self.assertEqual(_document_query(self.db, self.payload()).filter_by(stored_file_id=self.file_owned).count(), 1)
        self.assertEqual(self.db.execute(text(
            "SELECT COUNT(*) FROM kealex_file_audit_events WHERE file_id = :file_id AND action = 'link'"
        ), {"file_id": self.file_owned}).scalar_one(), 1)
        self.assertEqual(self.db.execute(text(
            "SELECT COUNT(*) FROM kealex_file_audit_events WHERE file_id = :file_id AND action = 'link_replay'"
        ), {"file_id": self.file_owned}).scalar_one(), 1)

    def test_database_constraint_rejects_concurrent_duplicate_file_link(self):
        common = dict(tenant_id="tenant-a", user_id="lawyer-a", escritorio_id="office-a",
                      processo_id="process-a", uploadado_por_id="lawyer-a", nome="novo.pdf",
                      tipo=TipoEnum.peticao, url_arquivo=f"/v1/lex/arquivos/{self.file_owned}",
                      stored_file_id=self.file_owned, tamanho_bytes=25)
        self.db.add(Documento(id="doc-unique-a", **common))
        self.db.commit()
        self.db.add(Documento(id="doc-unique-b", **common))
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_create_recovers_winning_row_after_concurrent_unique_conflict(self):
        body = DocumentoIn(
            processoId="process-a", nome="novo.pdf", tipo="peticao",
            urlArquivo=f"/v1/lex/arquivos/{self.file_owned}", tamanhoBytes=25,
        )
        original_commit = self.db.commit
        original_rollback = self.db.rollback

        commit_attempts = {"count": 0}

        def fail_first_commit_then_commit():
            commit_attempts["count"] += 1
            if commit_attempts["count"] == 1:
                raise IntegrityError("INSERT", {}, Exception("duplicate key"))
            original_commit()

        def rollback_then_commit_winner():
            original_rollback()
            self.db.add(Documento(
                id="doc-race-winner", tenant_id="tenant-a", user_id="lawyer-a",
                escritorio_id="office-a", processo_id="process-a", uploadado_por_id="lawyer-a",
                nome="novo.pdf", tipo=TipoEnum.peticao, url_arquivo=body.urlArquivo,
                stored_file_id=self.file_owned, tamanho_bytes=25,
            ))
            original_commit()

        with patch.object(self.db, "commit", side_effect=fail_first_commit_then_commit), \
                patch.object(self.db, "rollback", side_effect=rollback_then_commit_winner):
            result = create_doc(body, self.db, self.payload())

        self.assertEqual(result["id"], "doc-race-winner")
        self.assertEqual(_document_query(self.db, self.payload()).filter_by(stored_file_id=self.file_owned).count(), 1)
        self.assertEqual(self.db.execute(text(
            "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id"
        ), {"file_id": self.file_owned}).scalar_one(), "link_replay")

    def test_create_rejects_process_owned_by_another_lawyer(self):
        body = DocumentoIn(
            processoId="process-other-lawyer", nome="novo.pdf", tipo="peticao",
            urlArquivo=f"/v1/lex/arquivos/{self.file_owned}", tamanhoBytes=25,
        )
        with self.assertRaises(HTTPException) as error:
            create_doc(body, self.db, self.payload())
        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(_document_query(self.db, self.payload()).count(), 1)

    def test_create_rejects_external_unowned_mismatched_and_deleted_files(self):
        requests = (
            ("https://cdn.example.test/doc.pdf", "process-a", 422),
            (f"/v1/lex/arquivos/{self.file_other_owner}", "process-a", 404),
            (f"/v1/lex/arquivos/{self.file_wrong_process}", "process-a2", 404),
            (f"/v1/lex/arquivos/{self.file_deleted}", "process-a", 404),
        )
        for file_url, process_id, expected_status in requests:
            body = DocumentoIn(
                processoId=process_id, nome="nao-salvar.pdf", tipo="peticao",
                urlArquivo=file_url, tamanhoBytes=25,
            )
            with self.subTest(file_url=file_url, process_id=process_id), self.assertRaises(HTTPException) as error:
                create_doc(body, self.db, self.payload())
            self.assertEqual(error.exception.status_code, expected_status)
        self.assertEqual(_document_query(self.db, self.payload()).count(), 1)

    def test_update_cannot_replace_private_file_with_external_url(self):
        with self.assertRaises(HTTPException) as error:
            update_doc(
                DocumentoUpdate(id="doc-a", urlArquivo="https://cdn.example.test/forged.pdf"),
                self.db,
                self.payload(),
            )
        self.assertEqual(error.exception.status_code, 422)
        self.db.expire_all()
        self.assertEqual(self.db.get(Documento, "doc-a").url_arquivo, "/v1/lex/arquivos/file-a")

    def test_create_fails_closed_if_storage_metadata_table_is_missing(self):
        self.db.execute(text("DROP TABLE kealex_stored_files"))
        self.db.commit()
        body = DocumentoIn(
            processoId="process-a", nome="nao-salvar.pdf", tipo="peticao",
            urlArquivo=f"/v1/lex/arquivos/{self.file_owned}", tamanhoBytes=25,
        )
        with self.assertRaises(HTTPException) as error:
            create_doc(body, self.db, self.payload())
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(_document_query(self.db, self.payload()).count(), 1)
if __name__ == "__main__":
    unittest.main()
