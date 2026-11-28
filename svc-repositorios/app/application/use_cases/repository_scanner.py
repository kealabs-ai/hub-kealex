import asyncio
import hashlib
import json
import os
import re
import uuid
from pathlib import Path

import httpx
import aiofiles
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import (
    KEALEX_CLAMD_HOST, KEALEX_CLAMD_PORT, KEALEX_CLAMD_TIMEOUT_SECONDS,
    MAX_UPLOAD_BYTES, STORAGE_PATH,
)
from app.infrastructure.security.antivirus import MalwareDetectedError, ScannerUnavailableError, scan_file
from app.domain.entities.repository_types import StatusEnum, TipoRepositorioEnum
from app.infrastructure.database.models.repository_model import Arquivo, Repositorio


async def scan_repository(repository: Repositorio, db: Session):
    if repository.tipo == TipoRepositorioEnum.local:
        await _scan_local(repository, db)
    elif repository.tipo == TipoRepositorioEnum.cdn:
        await _scan_cdn(repository, db)
    elif repository.tipo == TipoRepositorioEnum.gdrive:
        await _scan_gdrive(repository, db)


async def _scan_local(repository: Repositorio, db: Session):
    path = Path(repository.caminho_local)
    if not path.exists():
        repository.status = StatusEnum.erro
        return

    for file_path in path.rglob("*"):
        if file_path.is_file():
            db.add(Arquivo(
                tenant_id=repository.tenant_id,
                repositorio_id=repository.id,
                nome=file_path.name,
                caminho=str(file_path.relative_to(path)),
                tamanho_bytes=file_path.stat().st_size,
                metadados=json.dumps({}),
            ))


async def _scan_cdn(repository: Repositorio, db: Session):
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(repository.url, timeout=10)
            if response.status_code == 200:
                files = response.json() if response.headers.get("content-type") == "application/json" else []
                for item in files:
                    db.add(Arquivo(
                        tenant_id=repository.tenant_id,
                        repositorio_id=repository.id,
                        nome=item.get("name", ""),
                        caminho=item.get("path", ""),
                        tamanho_bytes=item.get("size", 0),
                        metadados=json.dumps(item),
                    ))
    except Exception:
        repository.status = StatusEnum.erro


async def _scan_gdrive(repository: Repositorio, db: Session):
    try:
        token = os.getenv("GDRIVE_TOKEN")
        if not token:
            repository.status = StatusEnum.erro
            return

        query = f"'{repository.gdrive_folder_id}' in parents and trashed=false"
        url = f"https://www.googleapis.com/drive/v3/files?q={query}&fields=id,name,size,mimeType"
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            if response.status_code == 200:
                for item in response.json().get("files", []):
                    db.add(Arquivo(
                        tenant_id=repository.tenant_id,
                        repositorio_id=repository.id,
                        nome=item.get("name", ""),
                        caminho=item.get("id", ""),
                        tamanho_bytes=item.get("size", 0),
                        tipo_mime=item.get("mimeType"),
                        metadados=json.dumps(item),
                    ))
    except Exception:
        repository.status = StatusEnum.erro


def _safe_upload_name(filename: str | None) -> str:
    normalized = str(filename or "").replace(chr(92), "/").rsplit("/", 1)[-1]
    normalized = "".join("_" if ord(char) < 32 or ord(char) == 127 else char for char in normalized)
    normalized = normalized.strip(" .")
    if normalized in ("", ".", ".."):
        raise HTTPException(400, "Nome de arquivo inv??lido")
    return normalized[:255]


def _opaque_upload_path(filename: str) -> tuple[Path, Path]:
    root = Path(STORAGE_PATH).resolve()
    suffix = Path(filename).suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
        suffix = ""
    destination = (root / f"{uuid.uuid4().hex}{suffix}").resolve()
    if not destination.is_relative_to(root):
        raise HTTPException(400, "Caminho de arquivo inv??lido")
    return root, destination


async def save_uploaded_file(repository_id: str, file, tenant_id: str, db: Session):
    original_name = _safe_upload_name(file.filename)
    storage_root, file_path = _opaque_upload_path(original_name)
    storage_root.mkdir(parents=True, exist_ok=True)
    size = 0
    digest = hashlib.sha256()
    try:
        async with aiofiles.open(file_path, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Arquivo excede o limite de upload")
                await output.write(chunk)
                digest.update(chunk)
        if size == 0:
            raise HTTPException(400, "Arquivo vazio")
    except BaseException:
        file_path.unlink(missing_ok=True)
        raise

    try:
        await asyncio.to_thread(
            scan_file, file_path, KEALEX_CLAMD_HOST, KEALEX_CLAMD_PORT, KEALEX_CLAMD_TIMEOUT_SECONDS
        )
    except MalwareDetectedError:
        file_path.unlink(missing_ok=True)
        raise HTTPException(422, "Arquivo rejeitado pela verificacao antimalware") from None
    except ScannerUnavailableError:
        file_path.unlink(missing_ok=True)
        raise HTTPException(503, "Verificacao antimalware indisponivel; tente novamente mais tarde") from None
    except BaseException:
        file_path.unlink(missing_ok=True)
        raise

    uploaded = Arquivo(
        tenant_id=tenant_id,
        repositorio_id=repository_id,
        nome=original_name,
        caminho=file_path.relative_to(storage_root).as_posix(),
        tamanho_bytes=size,
        hash_arquivo=digest.hexdigest(),
        tipo_mime=file.content_type,
        metadados=json.dumps({}),
    )
    try:
        db.add(uploaded)
        db.commit()
    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise
    db.refresh(uploaded)
    return uploaded
