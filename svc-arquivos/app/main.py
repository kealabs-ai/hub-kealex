from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.database.models import FileAuditEvent, StoredFile
from app.infrastructure.database.session import get_db
from app.infrastructure.security.tenant_access import enforce_active_tenant
from app.infrastructure.security.antivirus import MalwareDetectedError, ScannerUnavailableError, scan_file

app = FastAPI(title="svc-arquivos")
logger = logging.getLogger(__name__)
bearer = HTTPBearer()
SECRET = os.getenv("KEALEX_SECRET_KEY") or os.getenv("KEALEX_JWT_SECRET")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "/data/uploads")).resolve()
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", "104857600"))
CLAMD_HOST = os.getenv("KEALEX_CLAMD_HOST", "").strip()
CLAMD_PORT = int(os.getenv("KEALEX_CLAMD_PORT", "3310"))
CLAMD_TIMEOUT_SECONDS = float(os.getenv("KEALEX_CLAMD_TIMEOUT_SECONDS", "120"))
CHUNK_SIZE = 1024 * 1024
ALLOWED_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".doc": (bytes.fromhex("D0CF11E0A1B11AE1"),),
    ".docx": (b"PK\x03\x04",),
}
SAFE_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


INTERNAL_ROLES = {"admin", "escritorio", "advogado", "juridico"}


class FileOwner(NamedTuple):
    tenant_id: str
    user_id: str
    role: str


def current_owner(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> FileOwner:
    if not SECRET:
        raise HTTPException(503, "Autenticação não configurada")
    try:
        claims = jwt.decode(credentials.credentials, SECRET, algorithms=["HS256"])
    except JWTError as exc:
        raise HTTPException(401, "Token inválido") from exc
    if claims.get("pre") is True:
        raise HTTPException(403, "Token temporario restrito ao faturamento")
    tenant_id, user_id = claims.get("tenant_id"), claims.get("sub")
    if not tenant_id or not user_id:
        raise HTTPException(401, "Token sem tenant ou usuário")
    if claims.get("role") not in INTERNAL_ROLES:
        raise HTTPException(403, "Perfil sem permissao para acessar arquivos")
    enforce_active_tenant(claims, db)
    try:
        return FileOwner(str(UUID(str(tenant_id))), str(UUID(str(user_id))), claims["role"])
    except ValueError as exc:
        raise HTTPException(401, "Identidade inválida") from exc


def owner_dir(owner: FileOwner | tuple[str, str]) -> Path:
    tenant_id, user_id = owner[:2]
    path = (UPLOAD_DIR / tenant_id / user_id).resolve()
    if not path.is_relative_to(UPLOAD_DIR):
        raise HTTPException(400, "Caminho inválido")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path, 0o700)
    return path


def _safe_filename(filename: str | None) -> tuple[str, str]:
    normalized = (filename or "arquivo").replace("\\", "/")
    name = Path(normalized).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    if not name or len(name) > 255:
        raise HTTPException(400, "Nome de arquivo inválido")
    extension = Path(name).suffix.lower()
    if extension not in ALLOWED_SIGNATURES:
        raise HTTPException(415, "Formato de arquivo não permitido")
    return name, extension


def _validate_uploaded_container(path: Path, extension: str) -> None:
    if extension != ".docx":
        return
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            required = {"[Content_Types].xml", "word/document.xml"}
            names = {entry.filename for entry in entries}
            unsafe_entries = any(
                not entry.filename
                or entry.filename.startswith(("/", "\\"))
                or "\\" in entry.filename
                or re.match(r"^[A-Za-z]:", entry.filename)
                or ".." in Path(entry.filename).parts
                or ((entry.external_attr >> 16) & 0o170000) == 0o120000
                for entry in entries
            )
            expanded_size = sum(entry.file_size for entry in entries)
            compressed_size = max(sum(entry.compress_size for entry in entries), 1)
            if (
                not required.issubset(names)
                or len(names) != len(entries)
                or unsafe_entries
                or expanded_size > min(MAX_UPLOAD_BYTES * 2, 200 * 1024 * 1024)
                or expanded_size / compressed_size > 100
                or any(entry.flag_bits & 0x1 for entry in entries)
                or archive.testzip() is not None
            ):
                raise HTTPException(415, "O arquivo DOCX nao possui uma estrutura valida")
    except zipfile.BadZipFile as exc:
        raise HTTPException(415, "O arquivo DOCX nao possui uma estrutura valida") from exc


def _audit(
    db: Session,
    owner: FileOwner | tuple[str, str],
    action: str,
    file_id: str | None = None,
) -> None:
    tenant_id, user_id = owner[:2]
    db.add(
        FileAuditEvent(
            id=str(uuid4()),
            tenant_id=tenant_id,
            actor_id=user_id,
            file_id=file_id,
            action=action,
            occurred_at=datetime.now(timezone.utc),
        )
    )


def _persist_upload_cleanup_failure(
    db: Session,
    owner: FileOwner,
    row: StoredFile,
    *,
    clear_idempotency_key: bool = False,
) -> bool:
    try:
        persisted = db.get(StoredFile, row.id)
        if persisted is None:
            row.deleted_at = datetime.now(timezone.utc)
            if clear_idempotency_key:
                row.idempotency_key = None
            db.add(row)
        else:
            persisted.deleted_at = datetime.now(timezone.utc)
        _audit(db, owner, "upload_cleanup_failed", row.id)
        db.commit()
        return True
    except Exception:
        db.rollback()
        logger.error("Private upload cleanup failure could not be persisted")
        return False


def _remove_deleted_bytes(
    db: Session,
    owner: FileOwner | tuple[str, str],
    path: Path,
    file_id: str,
) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        db.rollback()
        try:
            _audit(db, owner, "delete_cleanup_failed", file_id)
            db.commit()
        except Exception:
            db.rollback()
            logger.error("Private file cleanup failure could not be audited")
        logger.error("Private file cleanup failed after its tombstone was committed")
        raise HTTPException(
            503,
            "O arquivo foi removido do acesso, mas a limpeza do armazenamento falhou. Repita a exclusao.",
        ) from None


def _file_query(file_id: str, owner: FileOwner | tuple[str, str]):
    tenant_id, user_id = owner[:2]
    return select(StoredFile).where(
        StoredFile.id == file_id,
        StoredFile.tenant_id == tenant_id,
        StoredFile.uploaded_by_id == user_id,
        StoredFile.deleted_at.is_(None),
    )


def _metadata(row: StoredFile) -> dict:
    return {
        "id": row.id,
        "name": row.original_name,
        "size": row.size_bytes,
        "contentType": row.content_type,
        "sha256": row.sha256,
        "processId": row.process_id,
        "createdAt": row.created_at.isoformat() if row.created_at else None,
    }


def _stored_file_matches_metadata(path: Path, row: StoredFile) -> bool:
    try:
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as stored_file:
            while chunk := stored_file.read(CHUNK_SIZE):
                size += len(chunk)
                digest.update(chunk)
        return size == row.size_bytes and hmac.compare_digest(digest.hexdigest(), row.sha256)
    except OSError:
        return False


def _parse_file_id(file_id: str) -> str:
    try:
        return str(UUID(file_id))
    except ValueError as exc:
        raise HTTPException(404, "Arquivo não encontrado") from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "svc-arquivos"}


@app.post("/v1/lex/arquivos", status_code=201)
async def upload(
    file: UploadFile = File(...),
    process_id: str | None = Query(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    response: Response = None,
    owner: FileOwner = Depends(current_owner),
    db: Session = Depends(get_db),
) -> dict:
    original_name, extension = _safe_filename(file.filename)
    if idempotency_key is not None and not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", idempotency_key):
        raise HTTPException(400, "Chave de idempotencia invalida")
    if process_id is not None:
        try:
            process_id = str(UUID(process_id))
        except ValueError as exc:
            raise HTTPException(404, "Processo não encontrado") from exc
        process_sql = "SELECT id FROM processos WHERE id = :process_id AND tenant_id = :tenant_id"
        process_params = {"process_id": process_id, "tenant_id": owner.tenant_id}
        if owner.role in {"advogado", "juridico"}:
            process_sql += " AND advogado_id = :user_id"
            process_params["user_id"] = owner.user_id
        process = db.execute(text(process_sql), process_params).first()
        if not process:
            raise HTTPException(404, "Processo não encontrado")

    file_id = str(uuid4())
    directory = owner_dir(owner)
    staged_path = directory / f".{uuid4()}.upload"
    destination = directory / file_id
    destination_created = False
    size = 0
    digest = hashlib.sha256()
    signature_checked = False
    signature_prefix = bytearray()
    signatures = ALLOWED_SIGNATURES[extension]
    signature_prefix_limit = max(len(signature) for signature in signatures)
    row: StoredFile | None = None
    try:
        staged_descriptor = os.open(
            staged_path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
        with os.fdopen(staged_descriptor, "wb") as stream:
            while chunk := await file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Arquivo excede o limite permitido")
                if not signature_checked:
                    prefix_bytes_needed = signature_prefix_limit - len(signature_prefix)
                    signature_prefix.extend(chunk[:prefix_bytes_needed])
                    signature_matches = any(
                        signature_prefix.startswith(signature) for signature in signatures
                    )
                    signature_is_possible = any(
                        signature.startswith(signature_prefix) for signature in signatures
                    )
                    if not signature_matches and not signature_is_possible:
                        raise HTTPException(415, "O conteúdo não corresponde ao formato informado")
                    signature_checked = signature_matches
                digest.update(chunk)
                stream.write(chunk)
        if size == 0:
            raise HTTPException(400, "Arquivo vazio")
        if not signature_checked:
            raise HTTPException(415, "O conteúdo não corresponde ao formato informado")
        _validate_uploaded_container(staged_path, extension)
        if idempotency_key is not None:
            existing = db.execute(
                select(StoredFile).where(
                    StoredFile.tenant_id == owner.tenant_id,
                    StoredFile.uploaded_by_id == owner.user_id,
                    StoredFile.idempotency_key == idempotency_key,
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing.deleted_at is not None:
                    latest_action = db.execute(
                        select(FileAuditEvent.action)
                        .where(
                            FileAuditEvent.tenant_id == owner.tenant_id,
                            FileAuditEvent.actor_id == owner.user_id,
                            FileAuditEvent.file_id == existing.id,
                        )
                        .order_by(FileAuditEvent.occurred_at.desc())
                        .limit(1)
                    ).scalar_one_or_none()
                    if (
                        latest_action != "upload_cleanup_failed"
                        or existing.sha256 != digest.hexdigest()
                        or existing.process_id != process_id
                        or existing.original_name != original_name
                    ):
                        raise HTTPException(409, "Chave de idempotencia ja utilizada")
                    recovery_path = owner_dir(owner) / existing.id
                    if recovery_path.is_file():
                        _remove_deleted_bytes(db, owner, recovery_path, existing.id)
                    recovered_id = existing.id
                    db.delete(existing)
                    _audit(db, owner, "upload_cleanup_recovered", recovered_id)
                    db.commit()
                    existing = None
            if existing is not None:
                if (
                    existing.sha256 != digest.hexdigest()
                    or existing.process_id != process_id
                    or existing.original_name != original_name
                ):
                    raise HTTPException(409, "Chave de idempotencia ja utilizada")
                existing_path = owner_dir(owner) / existing.id
                if not existing_path.is_file() or not _stored_file_matches_metadata(existing_path, existing):
                    _audit(db, owner, "upload_replay_integrity_failed", existing.id)
                    db.commit()
                    raise HTTPException(
                        503,
                        detail={
                            "code": "upload_replay_unavailable",
                            "message": "O arquivo associado a esta repeticao nao esta disponivel com integridade confirmada.",
                        },
                    )
                if response is not None:
                    response.status_code = 200
                _audit(db, owner, "upload_replay", existing.id)
                db.commit()
                return _metadata(existing)

        try:
            scan_file(staged_path, CLAMD_HOST, CLAMD_PORT, CLAMD_TIMEOUT_SECONDS)
        except MalwareDetectedError:
            _audit(db, owner, "upload_blocked_malware", file_id)
            db.commit()
            raise HTTPException(422, "Arquivo bloqueado pela verificacao de seguranca") from None
        except ScannerUnavailableError:
            _audit(db, owner, "upload_scan_unavailable", file_id)
            db.commit()
            raise HTTPException(503, "Verificacao antimalware indisponivel; tente novamente mais tarde") from None

        row = StoredFile(
            id=file_id,
            tenant_id=owner.tenant_id,
            uploaded_by_id=owner.user_id,
            original_name=original_name,
            content_type=SAFE_MIME_TYPES[extension],
            size_bytes=size,
            sha256=digest.hexdigest(),
            process_id=process_id,
            idempotency_key=idempotency_key,
            created_at=datetime.now(timezone.utc),
        )
        descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        destination_created = True
        with os.fdopen(descriptor, "wb") as target, staged_path.open("rb") as source:
            shutil.copyfileobj(source, target, length=CHUNK_SIZE)
        staged_path.unlink(missing_ok=True)
        db.add(row)
        _audit(db, owner, "upload", file_id)
        db.commit()
        return _metadata(row)
    except IntegrityError:
        db.rollback()
        if destination_created:
            try:
                destination.unlink(missing_ok=True)
            except OSError:
                if row is not None:
                    _persist_upload_cleanup_failure(
                        db, owner, row, clear_idempotency_key=True
                    )
                raise HTTPException(
                    503,
                    detail={
                        "code": "upload_cleanup_pending",
                        "message": "O upload falhou e a limpeza ficou pendente; use recoveryId para repetir a exclusao do arquivo orfao.",
                        "recoveryId": row.id if row is not None else None,
                    },
                ) from None
        if idempotency_key is not None:
            existing = db.execute(
                select(StoredFile).where(
                    StoredFile.tenant_id == owner.tenant_id,
                    StoredFile.uploaded_by_id == owner.user_id,
                    StoredFile.idempotency_key == idempotency_key,
                )
            ).scalar_one_or_none()
            if (
                existing is not None
                and existing.deleted_at is None
                and existing.sha256 == digest.hexdigest()
                and existing.process_id == process_id
                and existing.original_name == original_name
            ):
                if response is not None:
                    response.status_code = 200
                _audit(db, owner, "upload_replay", existing.id)
                db.commit()
                return _metadata(existing)
            if existing is not None:
                raise HTTPException(409, "Chave de idempotencia ja utilizada")
        raise
    except Exception:
        db.rollback()
        if destination_created:
            try:
                destination.unlink(missing_ok=True)
            except OSError:
                if row is not None:
                    _persist_upload_cleanup_failure(db, owner, row)
                raise HTTPException(
                    503,
                    detail={
                        "code": "upload_cleanup_pending",
                        "message": "O upload falhou e a limpeza ficou pendente; use recoveryId para repetir a exclusao do arquivo orfao.",
                        "recoveryId": row.id if row is not None else None,
                    },
                ) from None
        raise
    finally:
        staged_path.unlink(missing_ok=True)
        await file.close()


@app.get("/v1/lex/arquivos")
def list_files(
    process_id: str | None = Query(default=None),
    owner: FileOwner = Depends(current_owner),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(StoredFile).where(
        StoredFile.tenant_id == owner.tenant_id,
        StoredFile.uploaded_by_id == owner.user_id,
        StoredFile.deleted_at.is_(None),
    )
    if process_id is not None:
        process_id = _parse_file_id(process_id)
        statement = statement.where(StoredFile.process_id == process_id)
    rows = db.execute(statement.order_by(StoredFile.created_at.desc())).scalars().all()
    _audit(db, owner, "list")
    db.commit()
    return [_metadata(row) for row in rows]


@app.get("/v1/lex/arquivos/{file_id}")
def download(
    file_id: str,
    owner: FileOwner = Depends(current_owner),
    db: Session = Depends(get_db),
) -> FileResponse:
    file_id = _parse_file_id(file_id)
    row = db.get(StoredFile, file_id)
    record_allowed = row is None or (
        row.tenant_id == owner[0]
        and row.uploaded_by_id == owner[1]
        and row.deleted_at is None
    )
    path = owner_dir(owner) / file_id
    if not record_allowed or not path.is_file():
        _audit(db, owner, "download_denied", file_id)
        db.commit()
        raise HTTPException(404, "Arquivo não encontrado")
    if row is not None and not _stored_file_matches_metadata(path, row):
        _audit(db, owner, "download_integrity_failed", file_id)
        db.commit()
        logger.error("Private file integrity verification failed")
        raise HTTPException(503, "A integridade do arquivo nao pode ser confirmada")
    _audit(db, owner, "download", file_id)
    db.commit()
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=row.original_name if row else "arquivo",
        headers={
            "Cache-Control": "private, no-store",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.delete("/v1/lex/arquivos/{file_id}", status_code=204, response_class=Response, response_model=None)
def delete(
    file_id: str,
    owner: FileOwner = Depends(current_owner),
    db: Session = Depends(get_db),
) -> None:
    file_id = _parse_file_id(file_id)
    row = db.get(StoredFile, file_id)
    if row is not None and (row.tenant_id != owner[0] or row.uploaded_by_id != owner[1]):
        _audit(db, owner, "delete_denied", file_id)
        db.commit()
        raise HTTPException(404, "Arquivo nao encontrado")
    path = owner_dir(owner) / file_id
    if row is not None and row.deleted_at is not None:
        if path.is_file():
            _remove_deleted_bytes(db, owner, path, file_id)
            _audit(db, owner, "delete_cleanup", file_id)
        else:
            _audit(db, owner, "delete_repeat", file_id)
        db.commit()
        return None
    if not path.is_file():
        if row is not None:
            row.deleted_at = datetime.now(timezone.utc)
            _audit(db, owner, "delete_missing_bytes", file_id)
            db.commit()
            return None
        _audit(db, owner, "delete_denied", file_id)
        db.commit()
        raise HTTPException(404, "Arquivo não encontrado")
    if row:
        row.deleted_at = datetime.now(timezone.utc)
    _audit(db, owner, "delete", file_id)
    db.commit()
    _remove_deleted_bytes(db, owner, path, file_id)
