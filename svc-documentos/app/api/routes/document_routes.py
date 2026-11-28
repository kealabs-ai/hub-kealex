from datetime import datetime, timezone
import re
import uuid as uuid_module

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import auth_guard
from app.api.schemas.document_schema import (
    DocumentoByProcessoIn,
    DocumentoDeleteIn,
    DocumentoGetIn,
    DocumentoIn,
    DocumentoUpdate,
)
from app.application.use_cases.document_presenter import _to_dict
from app.infrastructure.database.models.document_model import Documento
from app.infrastructure.database.session import get_db

router = APIRouter()
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def _document_query(db: Session, payload: dict):
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")
    return db.query(Documento).filter_by(
        tenant_id=payload.get("tenant_id"),
        uploadado_por_id=payload.get("sub"),
    )


def _process_for_upload(db: Session, process_id: str, payload: dict):
    role = payload.get("role")
    if role not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")

    conditions = ["id = :pid", "tenant_id = :tid"]
    params = {"pid": process_id, "tid": payload.get("tenant_id")}
    if role == "advogado":
        conditions.extend(["advogado_id = :user_id", "user_id = :user_id"])
        params["user_id"] = payload.get("sub")

    process = db.execute(
        text("SELECT id, escritorio_id FROM processos WHERE " + " AND ".join(conditions)),
        params,
    ).first()
    if not process:
        raise HTTPException(404, "Processo não encontrado no escopo autorizado")
    return process


def _require_owned_stored_file(
    db: Session,
    file_url: str,
    process_id: str,
    payload: dict,
) -> tuple[str, int]:
    match = re.fullmatch(r"/v1/lex/arquivos/([0-9a-fA-F-]{36})", file_url or "")
    if not match:
        raise HTTPException(422, "Documento deve referenciar arquivo enviado ao storage privado")
    try:
        file_id = str(uuid_module.UUID(match.group(1)))
    except ValueError as exc:
        raise HTTPException(422, "Identificador de arquivo invalido") from exc
    try:
        stored_file = db.execute(
            text(
                "SELECT tenant_id, uploaded_by_id, process_id, size_bytes, deleted_at "
                "FROM kealex_stored_files WHERE id = :file_id"
            ),
            {"file_id": file_id},
        ).mappings().first()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Metadados do storage nao estao disponiveis") from None
    if (
        not stored_file
        or stored_file["tenant_id"] != payload.get("tenant_id")
        or stored_file["uploaded_by_id"] != payload.get("sub")
        or stored_file["process_id"] != process_id
        or stored_file["deleted_at"] is not None
    ):
        raise HTTPException(404, "Arquivo nao encontrado no escopo autorizado")
    return file_id, stored_file["size_bytes"]


def _audit_stored_file(db: Session, file_id: str | None, payload: dict, action: str) -> None:
    db.execute(
        text(
            "INSERT INTO kealex_file_audit_events "
            "(id, tenant_id, actor_id, file_id, action, occurred_at) "
            "VALUES (:id, :tenant_id, :actor_id, :file_id, :action, :occurred_at)"
        ),
        {
            "id": str(uuid_module.uuid4()),
            "tenant_id": payload["tenant_id"],
            "actor_id": payload["sub"],
            "file_id": file_id,
            "action": action,
            "occurred_at": datetime.now(timezone.utc),
        },
    )


@router.get("/v1/lex/documentos")
@router.get("/k1/lex/documentos")
def list_docs(db: Session = Depends(get_db), payload=Depends(auth_guard)):
    documents = _document_query(db, payload).all()
    result = [_to_dict(d) for d in documents]
    _audit_stored_file(db, None, payload, "metadata_list")
    db.commit()
    return result


@router.post("/v1/lex/documentos/get")
@router.post("/k1/lex/documentos/get")
def get_doc(body: DocumentoGetIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    document = _document_query(db, payload).filter_by(id=body.id).first()
    if document:
        result = _to_dict(document)
        _audit_stored_file(db, document.stored_file_id, payload, "metadata_access")
        db.commit()
        return result
    if not document:
        raise HTTPException(404, "Não encontrado")
    return _to_dict(document)


@router.post("/v1/lex/documentos/by-processo")
@router.post("/k1/lex/documentos/by-processo")
def by_processo(body: DocumentoByProcessoIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    documents = _document_query(db, payload).filter_by(processo_id=body.processoId).all()
    result = [_to_dict(d) for d in documents]
    _audit_stored_file(db, None, payload, "metadata_list")
    db.commit()
    return result


@router.post("/v1/lex/documentos", status_code=201)
@router.post("/k1/lex/documentos", status_code=201)
def create_doc(body: DocumentoIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    process = _process_for_upload(db, body.processoId, payload)
    stored_file_id, stored_size_bytes = _require_owned_stored_file(
        db, body.urlArquivo, body.processoId, payload
    )
    existing = _document_query(db, payload).filter_by(
        processo_id=body.processoId,
        stored_file_id=stored_file_id,
    ).first()
    if existing:
        result = _to_dict(existing)
        _audit_stored_file(db, stored_file_id, payload, "link_replay")
        db.commit()
        return result
    document = Documento(
        tenant_id=payload["tenant_id"],
        user_id=payload["sub"],
        escritorio_id=process.escritorio_id if hasattr(process, "escritorio_id") else process[1],
        processo_id=body.processoId,
        uploadado_por_id=payload["sub"],
        nome=body.nome,
        tipo=body.tipo,
        url_arquivo=body.urlArquivo,
        stored_file_id=stored_file_id,
        tamanho_bytes=stored_size_bytes,
    )
    db.add(document)
    try:
        _audit_stored_file(db, stored_file_id, payload, "link")
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _document_query(db, payload).filter_by(
            processo_id=body.processoId,
            stored_file_id=stored_file_id,
        ).first()
        if existing:
            _audit_stored_file(db, stored_file_id, payload, "link_replay")
            db.commit()
            return _to_dict(existing)
        raise
    db.refresh(document)
    return _to_dict(document)


@router.post("/v1/lex/documentos/update")
@router.post("/k1/lex/documentos/update")
def update_doc(body: DocumentoUpdate, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    document = _document_query(db, payload).filter_by(id=body.id).first()
    if not document:
        raise HTTPException(404, "Não encontrado")
    data = body.model_dump(exclude_none=True, exclude={"id"})
    if "urlArquivo" in data:
        if data.pop("urlArquivo") != document.url_arquivo:
            raise HTTPException(422, "A referencia do arquivo e imutavel; envie uma nova versao")
    for key, value in data.items():
        setattr(document, key, value)
    document.updated_at = datetime.utcnow()
    _audit_stored_file(db, document.stored_file_id, payload, "metadata_update")
    db.commit()
    db.refresh(document)
    return _to_dict(document)


@router.post("/v1/lex/documentos/delete")
@router.post("/k1/lex/documentos/delete")
def delete_doc(body: DocumentoDeleteIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    document = _document_query(db, payload).filter_by(id=body.id).first()
    if not document:
        raise HTTPException(404, "Não encontrado")
    if document.stored_file_id:
        _audit_stored_file(db, document.stored_file_id, payload, "unlink")
    else:
        _audit_stored_file(db, None, payload, "metadata_delete")
    db.delete(document)
    db.commit()
    return {"ok": True}
