import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
VERTICAL_FLOW_PROBE = r'''
import importlib
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import text

backend_root, files_root, documents_root, workspace = sys.argv[1:]
database_path = Path(workspace) / "vertical-flow.sqlite"
upload_root = Path(workspace) / "uploads"
database_url = f"sqlite:///{database_path.as_posix()}"
assert database_url.startswith("sqlite:///")
os.environ.update({
    "KEALEX_DATABASE_URL": database_url,
    "KEALEX_SECRET_KEY": "vertical-flow-test-only",
    "KEALEX_JWT_SECRET": "vertical-flow-test-only",
    "SECRET_KEY": "vertical-flow-test-only",
    "UPLOAD_DIR": str(upload_root),
})


def import_service(root, module_name):
    for name in list(sys.modules):
        if name == "app" or name.startswith("app."):
            del sys.modules[name]
    for existing in (files_root, documents_root):
        while existing in sys.path:
            sys.path.remove(existing)
    sys.path.insert(0, root)
    return importlib.import_module(module_name)


tenant_id, user_id, process_id = str(uuid4()), str(uuid4()), str(uuid4())
token = jwt.encode(
    {"tenant_id": tenant_id, "sub": user_id, "role": "advogado"},
    "vertical-flow-test-only",
    algorithm="HS256",
)
headers = {"Authorization": f"Bearer {token}"}
pdf_bytes = b"%PDF-1.7 isolated vertical-flow document"

files_main = import_service(files_root, "app.main")
files_models = importlib.import_module("app.infrastructure.database.models")
files_session = importlib.import_module("app.infrastructure.database.session")
files_antivirus = importlib.import_module("app.infrastructure.security.antivirus")
files_main.UPLOAD_DIR = upload_root
files_models.Base.metadata.create_all(files_session.engine)
with files_session.engine.begin() as connection:
    connection.execute(text(
        "CREATE TABLE processos (id VARCHAR(36) PRIMARY KEY, tenant_id VARCHAR(36) NOT NULL, "
        "advogado_id VARCHAR(36), user_id VARCHAR(36), escritorio_id VARCHAR(36))"
    ))
    connection.execute(text(
        "CREATE TABLE tenants (id VARCHAR(36) PRIMARY KEY, ativo BOOLEAN NOT NULL, plano VARCHAR(32) NOT NULL, "
        "trial_expires_at DATETIME, subscription_status VARCHAR(32), subscription_expires_at DATETIME)"
    ))
    connection.execute(text(
        "INSERT INTO processos (id, tenant_id, advogado_id, user_id, escritorio_id) "
        "VALUES (:id, :tenant, :user, :user, :office)"
    ), {"id": process_id, "tenant": tenant_id, "user": user_id, "office": str(uuid4())})
    connection.execute(text(
        "INSERT INTO tenants (id, ativo, plano, trial_expires_at) "
        "VALUES (:id, 1, 'trial', :expires)"
    ), {"id": tenant_id, "expires": datetime.utcnow() + timedelta(days=1)})

files_main.SECRET = "vertical-flow-test-only"
with TestClient(files_main.app) as client:
    idempotency_key = "vertical-flow-file-1"
    with patch(
        "app.main.scan_file",
        side_effect=files_antivirus.ScannerUnavailableError("synthetic scanner outage"),
    ):
        rejected = client.post(
            "/v1/lex/arquivos",
            headers={**headers, "Idempotency-Key": idempotency_key},
            params={"process_id": process_id},
            files={"file": ("evidence.pdf", pdf_bytes, "application/pdf")},
        )
    assert rejected.status_code == 503, rejected.text
    with files_session.SessionLocal() as db:
        assert db.query(files_models.StoredFile).count() == 0
        assert db.query(files_models.FileAuditEvent).filter_by(action="upload_scan_unavailable").count() == 1
    assert not [path for path in upload_root.rglob("*") if path.is_file()]

    with patch("app.main.scan_file", return_value=None):
        uploaded = client.post(
            "/v1/lex/arquivos",
            headers={**headers, "Idempotency-Key": idempotency_key},
            params={"process_id": process_id},
            files={"file": ("evidence.pdf", pdf_bytes, "application/pdf")},
        )
        assert uploaded.status_code == 201, uploaded.text
        stored_file = uploaded.json()
        assert stored_file["processId"] == process_id
        file_id = stored_file["id"]

        with patch(
            "app.main.scan_file",
            side_effect=files_antivirus.ScannerUnavailableError("synthetic scanner outage"),
        ):
            upload_replay = client.post(
                "/v1/lex/arquivos",
                headers={**headers, "Idempotency-Key": idempotency_key},
                params={"process_id": process_id},
                files={"file": ("evidence.pdf", pdf_bytes, "application/pdf")},
            )
        assert upload_replay.status_code == 200, upload_replay.text
        assert upload_replay.json()["id"] == file_id

        files_list = client.get("/v1/lex/arquivos", headers=headers, params={"process_id": process_id})
        assert files_list.status_code == 200 and [row["id"] for row in files_list.json()] == [file_id]

documents_routes = import_service(documents_root, "app.api.routes.document_routes")
documents_models = importlib.import_module("app.infrastructure.database.models.document_model")
documents_session = importlib.import_module("app.infrastructure.database.session")
documents_models.Base.metadata.create_all(documents_session.engine)
db = documents_session.SessionLocal()
payload = {"tenant_id": tenant_id, "sub": user_id, "role": "advogado"}
body = documents_routes.DocumentoIn(
    processoId=process_id,
    nome="evidence.pdf",
    tipo="peticao",
    urlArquivo=f"/v1/lex/arquivos/{file_id}",
    tamanhoBytes=len(pdf_bytes),
)
try:
    linked = documents_routes.create_doc(body, db, payload)
    replay = documents_routes.create_doc(body, db, payload)
    listed_metadata = documents_routes.list_docs(db, payload)
    assert linked["urlArquivo"] == f"/v1/lex/arquivos/{file_id}"
    assert replay["id"] == linked["id"]
    assert len(listed_metadata) == 1 and listed_metadata[0]["urlArquivo"] == linked["urlArquivo"]
    assert db.get(documents_models.Documento, linked["id"]).stored_file_id == file_id
    audit_actions = db.execute(text(
        "SELECT action FROM kealex_file_audit_events WHERE file_id = :file_id ORDER BY occurred_at"
    ), {"file_id": file_id}).scalars().all()
    assert audit_actions.count("upload") == 1
    assert audit_actions.count("upload_replay") == 1
    assert audit_actions.count("link") == 1
    metadata_list_count = db.execute(text(
        "SELECT COUNT(*) FROM kealex_file_audit_events "
        "WHERE tenant_id = :tenant AND actor_id = :actor AND action = 'metadata_list'"
    ), {"tenant": tenant_id, "actor": user_id}).scalar_one()
    assert metadata_list_count == 1
    other_user = {"tenant_id": tenant_id, "sub": str(uuid4()), "role": "advogado"}
    assert documents_routes.list_docs(db, other_user) == []
    try:
        documents_routes.get_doc(
            documents_routes.DocumentoGetIn(id=linked["id"]), db, other_user
        )
    except HTTPException as error:
        assert error.status_code == 404
    else:
        raise AssertionError("another same-tenant user read document metadata")
    try:
        documents_routes.list_docs(db, {"tenant_id": tenant_id, "sub": str(uuid4()), "role": "cliente"})
    except HTTPException as error:
        assert error.status_code == 403
    else:
        raise AssertionError("client role read document metadata without an approved identity link")
finally:
    db.close()
    documents_session.engine.dispose()

files_main = import_service(files_root, "app.main")
with TestClient(files_main.app) as client:
    downloaded = client.get(f"/v1/lex/arquivos/{file_id}", headers=headers)
    assert downloaded.status_code == 200
    assert downloaded.content == pdf_bytes
    assert downloaded.headers["cache-control"] == "private, no-store"
    assert "attachment" in downloaded.headers["content-disposition"]
    other_user_token = jwt.encode(
        {"tenant_id": tenant_id, "sub": str(uuid4()), "role": "advogado"},
        "vertical-flow-test-only", algorithm="HS256",
    )
    other_user_download = client.get(
        f"/v1/lex/arquivos/{file_id}", headers={"Authorization": f"Bearer {other_user_token}"}
    )
    assert other_user_download.status_code == 404
    client_token = jwt.encode(
        {"tenant_id": tenant_id, "sub": str(uuid4()), "role": "cliente"},
        "vertical-flow-test-only", algorithm="HS256",
    )
    client_download = client.get(
        f"/v1/lex/arquivos/{file_id}", headers={"Authorization": f"Bearer {client_token}"}
    )
    assert client_download.status_code == 403

print("isolated upload -> metadata link/replay/list -> authorized download and denials passed")
'''


class DocumentVerticalFlowTests(unittest.TestCase):
    def test_upload_link_list_and_download_across_service_owners(self):
        with tempfile.TemporaryDirectory(prefix="kealex-document-flow-") as temp_dir:
            environment = os.environ.copy()
            environment.update({
                "KEALEX_DATABASE_URL": "sqlite:///must-be-overridden-in-probe",
                "KEALEX_SECRET_KEY": "vertical-flow-test-only",
                "KEALEX_JWT_SECRET": "vertical-flow-test-only",
                "SECRET_KEY": "vertical-flow-test-only",
            })
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    VERTICAL_FLOW_PROBE,
                    str(REPOSITORY_ROOT),
                    str(REPOSITORY_ROOT / "svc-arquivos"),
                    str(REPOSITORY_ROOT / "svc-documentos"),
                    temp_dir,
                ],
                cwd=REPOSITORY_ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("isolated upload -> metadata link/replay/list -> authorized download and denials passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
