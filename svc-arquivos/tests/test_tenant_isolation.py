import asyncio
import hashlib
import os
import tempfile
import io
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from unittest.mock import patch

_TEST_DB_DIR = tempfile.TemporaryDirectory(prefix="kealex-files-db-")
_TEST_DB_PATH = (Path(_TEST_DB_DIR.name) / "files.sqlite").as_posix()
os.environ["KEALEX_DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"
os.environ["KEALEX_SECRET_KEY"] = "test-secret-not-for-production"

from fastapi.testclient import TestClient
from fastapi import HTTPException, Response
from jose import jwt
from sqlalchemy import text

from app import main
from app.infrastructure.database.models import Base
from app.infrastructure.database.session import SessionLocal, engine


class ShortReadUpload:
    filename = "fragmented.pdf"
    content_type = "application/pdf"

    def __init__(self, content):
        self.content = content
        self.offset = 0

    async def read(self, size):
        chunk = self.content[self.offset:self.offset + min(size, 2)]
        self.offset += len(chunk)
        return chunk

    async def close(self):
        return None


class TenantFileIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE IF NOT EXISTS processos "
                "(id VARCHAR(36) PRIMARY KEY, tenant_id VARCHAR(36) NOT NULL, advogado_id VARCHAR(36) NULL)"
            ))
            connection.execute(text(
                "CREATE TABLE IF NOT EXISTS tenants ("
                "id VARCHAR(36) PRIMARY KEY, ativo BOOLEAN NOT NULL, plano VARCHAR(32) NOT NULL, "
                "trial_expires_at DATETIME NULL, subscription_status VARCHAR(32) NULL, "
                "subscription_expires_at DATETIME NULL)"
            ))

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        main.UPLOAD_DIR = Path(self.temp_dir.name).resolve()
        self.max_upload_bytes = main.MAX_UPLOAD_BYTES
        self.client = TestClient(main.app)
        self.scan_patch = patch("app.main.scan_file", return_value=None)
        self.scan_mock = self.scan_patch.start()
        self.tenant_a, self.user_a = str(uuid4()), str(uuid4())
        self.tenant_b, self.user_b = str(uuid4()), str(uuid4())
        self.process_a = str(uuid4())
        self.process_other = str(uuid4())
        with engine.begin() as connection:
            connection.execute(
                text("INSERT INTO processos (id, tenant_id, advogado_id) VALUES (:id, :tenant, :lawyer)"),
                {"id": self.process_a, "tenant": self.tenant_a, "lawyer": self.user_a},
            )
            connection.execute(
                text("INSERT INTO processos (id, tenant_id, advogado_id) VALUES (:id, :tenant, :lawyer)"),
                {"id": self.process_other, "tenant": self.tenant_a, "lawyer": self.user_b},
            )
            connection.execute(
                text("INSERT INTO tenants (id, ativo, plano, trial_expires_at) VALUES (:id, 1, 'trial', :expires)"),
                {"id": self.tenant_a, "expires": datetime.utcnow() + timedelta(days=7)},
            )
            connection.execute(
                text("INSERT INTO tenants (id, ativo, plano, trial_expires_at) VALUES (:id, 1, 'trial', :expires)"),
                {"id": self.tenant_b, "expires": datetime.utcnow() + timedelta(days=7)},
            )

    def tearDown(self):
        self.scan_patch.stop()
        main.MAX_UPLOAD_BYTES = self.max_upload_bytes
        self.temp_dir.cleanup()

    def token(self, tenant, user, role="advogado"):
        return jwt.encode(
            {"tenant_id": tenant, "sub": user, "role": role},
            main.SECRET,
            algorithm="HS256",
        )

    def headers(self, tenant, user, role="advogado"):
        return {"Authorization": f"Bearer {self.token(tenant, user, role)}"}

    def upload_pdf(self, headers, process_id=None, idempotency_key=None, content=b"%PDF-1.7\nprivate"):
        params = {"process_id": process_id} if process_id else {}
        request_headers = dict(headers)
        if idempotency_key is not None:
            request_headers["Idempotency-Key"] = idempotency_key
        return self.client.post(
            "/v1/lex/arquivos",
            headers=request_headers,
            params=params,
            files={"file": ("peticao.pdf", content, "application/pdf")},
        )

    def test_upload_requests_private_file_modes_and_enforces_posix_directory_mode(self):
        owner = self.headers(self.tenant_a, self.user_a)
        owner_directory = main.owner_dir((self.tenant_a, self.user_a))
        observed_modes = []
        observed_file_modes = []
        observed_directory_modes = []
        original_open = os.open

        def open_with_mode_tracking(path, flags, mode=0o777, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)):
                candidate = Path(path)
                if candidate.parent == owner_directory:
                    observed_modes.append(mode)
            return original_open(path, flags, mode, *args, **kwargs)

        def inspect_staged_permissions(path, *_args):
            observed_file_modes.append(os.stat(path).st_mode & 0o777)
            observed_directory_modes.append(os.stat(path.parent).st_mode & 0o777)

        with patch("app.main.os.open", side_effect=open_with_mode_tracking), \
                patch("app.main.scan_file", side_effect=inspect_staged_permissions):
            response = self.upload_pdf(owner)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(observed_modes, [0o600, 0o600])
        if os.name == "posix":
            self.assertEqual(observed_file_modes, [0o600])
            self.assertEqual(observed_directory_modes, [0o700])

    def test_upload_list_download_and_audit_are_tenant_scoped(self):
        owner = self.headers(self.tenant_a, self.user_a)
        other_tenant = self.headers(self.tenant_b, self.user_b)
        uploaded = self.upload_pdf(owner, self.process_a)
        self.assertEqual(uploaded.status_code, 201)
        metadata = uploaded.json()
        self.assertEqual(metadata["processId"], self.process_a)
        self.assertEqual(metadata["sha256"], hashlib.sha256(b"%PDF-1.7\nprivate").hexdigest())

        listed = self.client.get("/v1/lex/arquivos", headers=owner, params={"process_id": self.process_a})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["id"] for item in listed.json()], [metadata["id"]])
        self.assertEqual(self.client.get("/v1/lex/arquivos", headers=other_tenant).json(), [])

        downloaded = self.client.get(f"/v1/lex/arquivos/{metadata['id']}", headers=owner)
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.content, b"%PDF-1.7\nprivate")
        self.assertIn("attachment", downloaded.headers["content-disposition"])
        self.assertEqual(downloaded.headers["cache-control"], "private, no-store")
        self.assertEqual(downloaded.headers["pragma"], "no-cache")
        self.assertEqual(downloaded.headers["x-content-type-options"], "nosniff")

        denied = self.client.get(
            f"/v1/lex/arquivos/{metadata['id']}",
            headers=self.headers(self.tenant_a, self.user_b),
        )
        self.assertEqual(denied.status_code, 404)
        with engine.connect() as connection:
            events = connection.execute(
                text("SELECT action, actor_id FROM kealex_file_audit_events WHERE tenant_id = :tenant_id"),
                {"tenant_id": self.tenant_a},
            ).all()
        self.assertEqual(
            set(events),
            {
                ("upload", self.user_a),
                ("list", self.user_a),
                ("download", self.user_a),
                ("download_denied", self.user_b),
            },
        )

    def test_upload_accepts_a_valid_signature_split_across_short_reads(self):
        owner = main.FileOwner(self.tenant_a, self.user_a, "advogado")
        content = b"%PDF-1.7\nfragmented signature"
        with SessionLocal() as db:
            result = asyncio.run(main.upload(
                file=ShortReadUpload(content),
                process_id=None,
                idempotency_key=None,
                response=Response(),
                owner=owner,
                db=db,
            ))

        stored_path = main.owner_dir(owner) / result["id"]
        self.assertTrue(stored_path.exists())
        self.assertEqual(stored_path.read_bytes(), content)
        self.assertEqual(result["size"], len(content))

    def test_upload_rejects_incomplete_signature_after_short_reads(self):
        owner = main.FileOwner(self.tenant_a, self.user_a, "advogado")
        with SessionLocal() as db:
            stored_count_before = db.query(main.StoredFile).count()
            with self.assertRaises(HTTPException) as error:
                asyncio.run(main.upload(
                    file=ShortReadUpload(b"%PD"),
                    process_id=None,
                    idempotency_key=None,
                    response=Response(),
                    owner=owner,
                    db=db,
                ))
            self.assertEqual(error.exception.status_code, 415)
            self.assertEqual(db.query(main.StoredFile).count(), stored_count_before)

        self.scan_mock.assert_not_called()
        self.assertEqual([path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()], [])

    def test_rejects_mismatched_content_and_cleans_partial_file(self):
        response = self.client.post(
            "/v1/lex/arquivos",
            headers=self.headers(self.tenant_a, self.user_a),
            files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        )
        self.assertEqual(response.status_code, 415)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_rejects_docx_that_only_matches_zip_magic(self):
        response = self.client.post(
            "/v1/lex/arquivos",
            headers=self.headers(self.tenant_a, self.user_a),
            files={"file": ("fake.docx", b"PK\x03\x04not-an-office-package", "application/octet-stream")},
        )
        self.assertEqual(response.status_code, 415)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_accepts_docx_with_required_office_entries(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("word/document.xml", "<document/>")
        response = self.client.post(
            "/v1/lex/arquivos",
            headers=self.headers(self.tenant_a, self.user_a),
            files={"file": ("valid.docx", buffer.getvalue(), "application/octet-stream")},
        )
        self.assertEqual(response.status_code, 201)

    def test_rejects_docx_with_path_traversal_entries(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("word/document.xml", "<document/>")
            archive.writestr("word/../../outside.xml", "unsafe")
        response = self.client.post(
            "/v1/lex/arquivos",
            headers=self.headers(self.tenant_a, self.user_a),
            files={"file": ("unsafe.docx", buffer.getvalue(), "application/octet-stream")},
        )
        self.assertEqual(response.status_code, 415)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_oversize_upload_is_rejected_without_persisting_bytes(self):
        main.MAX_UPLOAD_BYTES = 5
        response = self.upload_pdf(self.headers(self.tenant_a, self.user_a))
        self.assertEqual(response.status_code, 413)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_metadata_commit_failure_removes_bytes_and_rolls_back_audit(self):
        session_factory = SessionLocal

        class CommitFailureSession:
            def __init__(self, session):
                self.session = session

            def __getattr__(self, name):
                return getattr(self.session, name)

            def commit(self):
                raise RuntimeError("simulated metadata persistence failure")

            def rollback(self):
                self.session.rollback()

        def failing_db():
            session = session_factory()
            try:
                yield CommitFailureSession(session)
            finally:
                session.close()

        main.app.dependency_overrides[main.get_db] = failing_db
        try:
            client = TestClient(main.app, raise_server_exceptions=False)
            response = client.post(
                "/v1/lex/arquivos",
                headers=self.headers(self.tenant_a, self.user_a),
                files={"file": ("peticao.pdf", b"%PDF-1.7\\nprivate", "application/pdf")},
            )
        finally:
            main.app.dependency_overrides.pop(main.get_db, None)

        self.assertEqual(response.status_code, 500)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])
        with engine.connect() as connection:
            stored_count = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_stored_files WHERE tenant_id = :tenant_id"
            ), {"tenant_id": self.tenant_a}).scalar_one()
            audit_count = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_file_audit_events "
                "WHERE tenant_id = :tenant_id AND action = 'upload'"
            ), {"tenant_id": self.tenant_a}).scalar_one()
        self.assertEqual(stored_count, 0)
        self.assertEqual(audit_count, 0)

    def test_failed_upload_cleanup_persists_tombstone_and_same_key_retry_recovers(self):
        session_factory = SessionLocal
        commit_calls = {"count": 0}
        original_unlink = Path.unlink
        unlink_failed = {"done": False}

        class TransientCommitFailureSession:
            def __init__(self, session):
                self.session = session

            def __getattr__(self, name):
                return getattr(self.session, name)

            def commit(self):
                if commit_calls["count"] == 0:
                    commit_calls["count"] += 1
                    raise RuntimeError("simulated transient metadata persistence failure")
                return self.session.commit()

            def rollback(self):
                return self.session.rollback()

        def failing_once_db():
            session = session_factory()
            try:
                yield TransientCommitFailureSession(session)
            finally:
                session.close()

        def fail_destination_unlink_once(path, *args, **kwargs):
            if not unlink_failed["done"] and path.parent != main.UPLOAD_DIR:
                try:
                    UUID(path.name)
                except ValueError:
                    pass
                else:
                    unlink_failed["done"] = True
                    raise OSError("simulated temporary filesystem failure")
            return original_unlink(path, *args, **kwargs)

        main.app.dependency_overrides[main.get_db] = failing_once_db
        try:
            with patch.object(Path, "unlink", fail_destination_unlink_once):
                failed = self.upload_pdf(
                    self.headers(self.tenant_a, self.user_a),
                    idempotency_key="cleanup-retry-01",
                )
        finally:
            main.app.dependency_overrides.pop(main.get_db, None)

        self.assertEqual(failed.status_code, 503)
        self.assertEqual(failed.json()["detail"]["code"], "upload_cleanup_pending")
        recovery_id = failed.json()["detail"]["recoveryId"]
        orphan_path = main.owner_dir((self.tenant_a, self.user_a)) / recovery_id
        self.assertTrue(orphan_path.is_file())
        with engine.connect() as connection:
            row = connection.execute(text(
                "SELECT deleted_at FROM kealex_stored_files WHERE id = :id"
            ), {"id": recovery_id}).one()
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :id ORDER BY occurred_at"
            ), {"id": recovery_id}).scalars().all()
        self.assertIsNotNone(row.deleted_at)
        self.assertEqual(actions, ["upload_cleanup_failed"])

        retried = self.upload_pdf(
            {**self.headers(self.tenant_a, self.user_a), "Idempotency-Key": "cleanup-retry-01"}
        )
        self.assertEqual(retried.status_code, 201)
        self.assertNotEqual(retried.json()["id"], recovery_id)
        self.assertFalse(orphan_path.exists())
        with engine.connect() as connection:
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :id ORDER BY occurred_at"
            ), {"id": recovery_id}).scalars().all()
        self.assertEqual(actions, ["upload_cleanup_failed", "upload_cleanup_recovered"])

    def test_orphan_recovery_id_remains_usable_when_tombstone_persistence_fails(self):
        session_factory = SessionLocal
        original_unlink = Path.unlink
        unlink_failed = {"done": False}

        class UnavailableCommitSession:
            def __init__(self, session):
                self.session = session

            def __getattr__(self, name):
                return getattr(self.session, name)

            def commit(self):
                raise RuntimeError("simulated database outage")

            def rollback(self):
                return self.session.rollback()

        def failing_db():
            session = session_factory()
            try:
                yield UnavailableCommitSession(session)
            finally:
                session.close()

        def fail_destination_unlink_once(path, *args, **kwargs):
            if not unlink_failed["done"]:
                try:
                    UUID(path.name)
                except ValueError:
                    pass
                else:
                    unlink_failed["done"] = True
                    raise OSError("simulated filesystem outage")
            return original_unlink(path, *args, **kwargs)

        main.app.dependency_overrides[main.get_db] = failing_db
        try:
            with patch.object(Path, "unlink", fail_destination_unlink_once):
                failed = self.upload_pdf(
                    self.headers(self.tenant_a, self.user_a),
                    idempotency_key="orphan-delete-recovery-01",
                )
        finally:
            main.app.dependency_overrides.pop(main.get_db, None)

        self.assertEqual(failed.status_code, 503)
        recovery_id = failed.json()["detail"]["recoveryId"]
        self.assertIsNotNone(recovery_id)
        orphan_path = main.owner_dir((self.tenant_a, self.user_a)) / recovery_id
        self.assertTrue(orphan_path.is_file())
        with engine.connect() as connection:
            row_count = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_stored_files WHERE id = :file_id"
            ), {"file_id": recovery_id}).scalar_one()
        self.assertEqual(row_count, 0)

        recovered = self.client.delete(f"/v1/lex/arquivos/{recovery_id}",
                                       headers=self.headers(self.tenant_a, self.user_a))
        self.assertEqual(recovered.status_code, 204)
        self.assertFalse(orphan_path.exists())

    def test_upload_idempotency_reuses_file_and_records_replay(self):
        owner = self.headers(self.tenant_a, self.user_a)
        first = self.upload_pdf(owner, self.process_a, "retry-01")
        replay = self.upload_pdf(owner, self.process_a, "retry-01")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], first.json()["id"])
        self.assertEqual(len([p for p in main.UPLOAD_DIR.rglob("*") if p.is_file()]), 1)
        with engine.connect() as connection:
            stored_count = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_stored_files "
                "WHERE tenant_id = :tenant_id AND uploaded_by_id = :user_id AND idempotency_key = :key"
            ), {"tenant_id": self.tenant_a, "user_id": self.user_a, "key": "retry-01"}).scalar_one()
            replay_count = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_file_audit_events "
                "WHERE tenant_id = :tenant_id AND file_id = :file_id AND action = 'upload_replay'"
            ), {"tenant_id": self.tenant_a, "file_id": first.json()["id"]}).scalar_one()
        self.assertEqual(stored_count, 1)
        self.assertEqual(replay_count, 1)

    def test_idempotent_upload_replay_does_not_depend_on_scanner_availability(self):
        owner = self.headers(self.tenant_a, self.user_a)
        first = self.upload_pdf(owner, process_id=self.process_a, idempotency_key="scanner-replay-01")
        self.assertEqual(first.status_code, 201)
        self.scan_mock.reset_mock()
        self.scan_mock.side_effect = main.ScannerUnavailableError("synthetic outage")

        replay = self.upload_pdf(owner, process_id=self.process_a, idempotency_key="scanner-replay-01")

        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["id"], first.json()["id"])
        self.scan_mock.assert_not_called()
        with engine.connect() as connection:
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at"
            ), {"file_id": first.json()["id"]}).scalars().all()
        self.assertEqual(actions, ["upload", "upload_replay"])

    def test_idempotent_upload_replay_fails_when_persisted_bytes_are_missing_or_corrupt(self):
        owner = self.headers(self.tenant_a, self.user_a)
        first = self.upload_pdf(owner, idempotency_key="scanner-replay-integrity-01")
        self.assertEqual(first.status_code, 201)
        stored_path = main.owner_dir((self.tenant_a, self.user_a)) / first.json()["id"]
        stored_path.write_bytes(b"%PDF-1.7\\ncorrupted")
        self.scan_mock.reset_mock()
        self.scan_mock.side_effect = main.ScannerUnavailableError("synthetic outage")

        replay = self.upload_pdf(owner, idempotency_key="scanner-replay-integrity-01")

        self.assertEqual(replay.status_code, 503)
        self.assertEqual(replay.json()["detail"]["code"], "upload_replay_unavailable")
        self.scan_mock.assert_not_called()
        with engine.connect() as connection:
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at"
            ), {"file_id": first.json()["id"]}).scalars().all()
        self.assertEqual(actions, ["upload", "upload_replay_integrity_failed"])

    def test_upload_idempotency_rejects_different_content_and_preserves_original(self):
        owner = self.headers(self.tenant_a, self.user_a)
        first = self.upload_pdf(owner, idempotency_key="retry-02")
        conflicting = self.upload_pdf(owner, idempotency_key="retry-02", content=b"%PDF-1.7\\nchanged")
        changed_process = self.upload_pdf(owner, self.process_a, "retry-02")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(conflicting.status_code, 409)
        self.assertEqual(changed_process.status_code, 409)
        downloaded = self.client.get(f"/v1/lex/arquivos/{first.json()['id']}", headers=owner)
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.content, b"%PDF-1.7\nprivate")
        self.assertEqual(len([p for p in main.UPLOAD_DIR.rglob("*") if p.is_file()]), 1)

    def test_upload_idempotency_is_scoped_to_owner(self):
        owner = self.headers(self.tenant_a, self.user_a)
        colleague = self.headers(self.tenant_a, self.user_b)
        first = self.upload_pdf(owner, idempotency_key="retry-03")
        colleague_upload = self.upload_pdf(colleague, idempotency_key="retry-03")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(colleague_upload.status_code, 201)
        self.assertNotEqual(first.json()["id"], colleague_upload.json()["id"])

    def test_uuid_collision_does_not_overwrite_or_remove_existing_bytes(self):
        owner = self.headers(self.tenant_a, self.user_a)
        collision_id = str(uuid4())
        existing_path = main.owner_dir((self.tenant_a, self.user_a)) / collision_id
        existing_path.write_bytes(b"existing private bytes")
        generated_stage_id = uuid4()

        with patch.object(main, "uuid4", side_effect=[UUID(collision_id), generated_stage_id]):
            client = TestClient(main.app, raise_server_exceptions=False)
            response = client.post(
                "/v1/lex/arquivos",
                headers=owner,
                files={"file": ("peticao.pdf", b"%PDF-1.7\nprivate", "application/pdf")},
            )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(existing_path.read_bytes(), b"existing private bytes")
        staged_files = [path for path in existing_path.parent.rglob("*") if path.name.endswith(".upload")]
        self.assertEqual(staged_files, [])

    def test_inactive_tenant_cannot_upload(self):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE tenants SET ativo = 0 WHERE id = :tenant"),
                {"tenant": self.tenant_a},
            )
        response = self.upload_pdf(self.headers(self.tenant_a, self.user_a, role="admin"))
        self.assertEqual(response.status_code, 403)

    def test_trial_without_expiration_is_denied(self):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE tenants SET trial_expires_at = NULL WHERE id = :tenant_id"),
                {"tenant_id": self.tenant_a},
            )

        response = self.client.get("/v1/lex/arquivos", headers=self.headers(self.tenant_a, self.user_a))

        self.assertEqual(response.status_code, 403)

    def test_client_role_cannot_access_files_without_verified_client_association(self):
        headers = self.headers(self.tenant_a, self.user_a, role="cliente")
        listed = self.client.get("/v1/lex/arquivos", headers=headers)
        uploaded = self.upload_pdf(headers)
        self.assertEqual(listed.status_code, 403)
        self.assertEqual(uploaded.status_code, 403)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_delete_is_audited_and_hides_metadata(self):
        owner = self.headers(self.tenant_a, self.user_a)
        uploaded = self.upload_pdf(owner)
        file_id = uploaded.json()["id"]
        deleted = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(deleted.status_code, 204)
        repeated_delete = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(repeated_delete.status_code, 204)
        self.assertEqual(self.client.get(f"/v1/lex/arquivos/{file_id}", headers=owner).status_code, 404)
        self.assertEqual(self.client.get("/v1/lex/arquivos", headers=owner).json(), [])

    def test_delete_cleanup_failure_is_audited_and_retryable(self):
        owner = self.headers(self.tenant_a, self.user_a)
        uploaded = self.upload_pdf(owner)
        self.assertEqual(uploaded.status_code, 201)
        file_id = uploaded.json()["id"]
        stored_path = main.owner_dir((self.tenant_a, self.user_a)) / file_id
        original_unlink = Path.unlink
        failed_once = False

        def unlink_with_one_failure(path, *args, **kwargs):
            nonlocal failed_once
            if path == stored_path and not failed_once:
                failed_once = True
                raise PermissionError("simulated locked file")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", unlink_with_one_failure):
            failed_delete = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)

        self.assertEqual(failed_delete.status_code, 503)
        self.assertTrue(stored_path.is_file())
        with engine.connect() as connection:
            deleted_at = connection.execute(text(
                "SELECT deleted_at FROM kealex_stored_files WHERE id = :file_id"
            ), {"file_id": file_id}).scalar_one()
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at"
            ), {"file_id": file_id}).scalars().all()
        self.assertIsNotNone(deleted_at)
        self.assertEqual(actions, ["upload", "delete", "delete_cleanup_failed"])

        retried_delete = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(retried_delete.status_code, 204)
        self.assertFalse(stored_path.exists())
        with engine.connect() as connection:
            final_action = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at DESC LIMIT 1"
            ), {"file_id": file_id}).scalar_one()
        self.assertEqual(final_action, "delete_cleanup")

    def test_download_denies_bytes_for_soft_deleted_metadata(self):
        owner = self.headers(self.tenant_a, self.user_a)
        file_id = str(uuid4())
        owner_dir = main.owner_dir((self.tenant_a, self.user_a))
        (owner_dir / file_id).write_bytes(b"%PDF-1.7\ndeleted")
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO kealex_stored_files "
                "(id, tenant_id, uploaded_by_id, original_name, content_type, size_bytes, sha256, created_at, deleted_at) "
                "VALUES (:id, :tenant, :user, :name, :content_type, :size, :sha, :created, :deleted)"
            ), {
                "id": file_id,
                "tenant": self.tenant_a,
                "user": self.user_a,
                "name": "deleted.pdf",
                "content_type": "application/pdf",
                "size": len(b"%PDF-1.7\ndeleted"),
                "sha": hashlib.sha256(b"%PDF-1.7\ndeleted").hexdigest(),
                "created": datetime.now(timezone.utc),
                "deleted": datetime.now(timezone.utc),
            })
        response = self.client.get(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(response.status_code, 404)
        cleaned = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(cleaned.status_code, 204)
        self.assertFalse((owner_dir / file_id).exists())

    def test_download_fails_closed_and_audits_when_stored_bytes_are_corrupted(self):
        owner = self.headers(self.tenant_a, self.user_a)
        uploaded = self.upload_pdf(owner)
        self.assertEqual(uploaded.status_code, 201)
        file_id = uploaded.json()["id"]
        stored_path = main.owner_dir((self.tenant_a, self.user_a)) / file_id
        stored_path.write_bytes(b"%PDF-1.7\\nmodified after upload")

        response = self.client.get(f"/v1/lex/arquivos/{file_id}", headers=owner)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"modified after upload", response.content)
        with engine.connect() as connection:
            actions = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at"
            ), {"file_id": file_id}).scalars().all()
        self.assertEqual(actions, ["upload", "download_integrity_failed"])

    def test_legacy_file_without_metadata_remains_owner_scoped(self):
        owner = self.headers(self.tenant_a, self.user_a)
        file_id = str(uuid4())
        owner_dir = main.owner_dir((self.tenant_a, self.user_a))
        (owner_dir / file_id).write_bytes(b"%PDF-1.7\nlegacy")
        response = self.client.get(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"%PDF-1.7\nlegacy")

    def test_delete_tombstones_active_metadata_when_bytes_are_missing(self):
        owner = self.headers(self.tenant_a, self.user_a)
        file_id = str(uuid4())
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO kealex_stored_files "
                "(id, tenant_id, uploaded_by_id, original_name, content_type, size_bytes, sha256, created_at, deleted_at) "
                "VALUES (:id, :tenant, :user, :name, :content_type, :size, :sha, :created, NULL)"
            ), {
                "id": file_id,
                "tenant": self.tenant_a,
                "user": self.user_a,
                "name": "missing.pdf",
                "content_type": "application/pdf",
                "size": 0,
                "sha": hashlib.sha256(b"").hexdigest(),
                "created": datetime.now(timezone.utc),
            })
        response = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get("/v1/lex/arquivos", headers=owner).json(), [])
        with engine.connect() as connection:
            action = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id"
            ), {"file_id": file_id}).scalar_one()
        self.assertEqual(action, "delete_missing_bytes")

    def test_process_link_must_belong_to_authenticated_tenant(self):
        response = self.upload_pdf(
            self.headers(self.tenant_b, self.user_b),
            self.process_a,
        )
        self.assertEqual(response.status_code, 404)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_lawyer_cannot_link_upload_to_another_lawyers_process(self):
        response = self.upload_pdf(
            self.headers(self.tenant_a, self.user_a),
            self.process_other,
        )
        self.assertEqual(response.status_code, 404)
        files = [path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()]
        self.assertEqual(files, [])

    def test_same_tenant_user_cannot_list_download_or_delete_colleague_file(self):
        owner = self.headers(self.tenant_a, self.user_a)
        colleague = self.headers(self.tenant_a, self.user_b)
        uploaded = self.upload_pdf(owner)
        self.assertEqual(uploaded.status_code, 201)
        file_id = uploaded.json()["id"]

        listed = self.client.get("/v1/lex/arquivos", headers=colleague)
        downloaded = self.client.get(f"/v1/lex/arquivos/{file_id}", headers=colleague)
        deleted = self.client.delete(f"/v1/lex/arquivos/{file_id}", headers=colleague)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json(), [])
        self.assertEqual(downloaded.status_code, 404)
        self.assertEqual(deleted.status_code, 404)

        owner_download = self.client.get(f"/v1/lex/arquivos/{file_id}", headers=owner)
        self.assertEqual(owner_download.status_code, 200)
        self.assertEqual(owner_download.content, b"%PDF-1.7\nprivate")


    def test_detected_malware_is_audited_and_never_persisted(self):
        with patch("app.main.scan_file", side_effect=main.MalwareDetectedError()):
            response = self.upload_pdf(self.headers(self.tenant_a, self.user_a))

        self.assertEqual(response.status_code, 422)
        self.assertEqual([path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()], [])
        with engine.connect() as connection:
            stored = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_stored_files WHERE tenant_id = :tenant AND uploaded_by_id = :user"
            ), {"tenant": self.tenant_a, "user": self.user_a}).scalar_one()
            action = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE tenant_id = :tenant AND action = 'upload_blocked_malware'"
            ), {"tenant": self.tenant_a}).scalar_one()
        self.assertEqual(stored, 0)
        self.assertEqual(action, "upload_blocked_malware")

    def test_unavailable_scanner_fails_closed_and_is_audited(self):
        with patch("app.main.scan_file", side_effect=main.ScannerUnavailableError()):
            response = self.upload_pdf(self.headers(self.tenant_a, self.user_a))

        self.assertEqual(response.status_code, 503)
        self.assertEqual([path for path in main.UPLOAD_DIR.rglob("*") if path.is_file()], [])
        with engine.connect() as connection:
            stored = connection.execute(text(
                "SELECT COUNT(*) FROM kealex_stored_files WHERE tenant_id = :tenant AND uploaded_by_id = :user"
            ), {"tenant": self.tenant_a, "user": self.user_a}).scalar_one()
            action = connection.execute(text(
                "SELECT action FROM kealex_file_audit_events WHERE tenant_id = :tenant AND action = 'upload_scan_unavailable'"
            ), {"tenant": self.tenant_a}).scalar_one()
        self.assertEqual(stored, 0)
        self.assertEqual(action, "upload_scan_unavailable")
def tearDownModule():
    engine.dispose()
    _TEST_DB_DIR.cleanup()


if __name__ == "__main__":
    unittest.main()
