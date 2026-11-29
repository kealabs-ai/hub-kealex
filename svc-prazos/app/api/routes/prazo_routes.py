from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.dependencies import auth_guard
from app.api.schemas.prazo_schema import PrazoIn, PrazoGetIn, PrazoByProcessoIn, PrazoVencendoIn, PrazoUpdate, PrazoDeleteIn
from app.application.use_cases.due_date_window import due_date_window
from app.application.use_cases.prazo_presenter import _to_dict
from app.domain.entities.prazo_status import StatusEnum
from app.infrastructure.database.models.prazo_model import Prazo
from app.infrastructure.database.session import get_db
router = APIRouter()
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def _prazo_query(db: Session, payload: dict):
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")
    query = db.query(Prazo).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.filter_by(advogado_id=payload.get("sub"))
    return query

@router.get("/v1/lex/prazos")
@router.get("/k1/lex/prazos")
def list_prazos(db: Session = Depends(get_db), payload=Depends(auth_guard)):
    return [_to_dict(p) for p in _prazo_query(db, payload).all()]

@router.post("/v1/lex/prazos/get")
@router.post("/k1/lex/prazos/get")
def get_prazo(body: PrazoGetIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    p = _prazo_query(db, payload).filter_by(id=body.id).first()
    if not p:
        raise HTTPException(404, "Não encontrado")
    return _to_dict(p)

@router.post("/v1/lex/prazos/vencendo")
@router.post("/k1/lex/prazos/vencendo")
def vencendo(body: PrazoVencendoIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    query = _prazo_query(db, payload)
    hoje, limite = due_date_window(body.dias)
    rows = query.filter(
        Prazo.data_vencimento >= hoje,
        Prazo.data_vencimento <= limite,
        Prazo.status == StatusEnum.pendente
    ).all()
    return [_to_dict(p) for p in rows]

@router.post("/v1/lex/prazos/by-processo")
@router.post("/k1/lex/prazos/by-processo")
def by_processo(body: PrazoByProcessoIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    return [_to_dict(p) for p in _prazo_query(db, payload).filter_by(
        processo_id=body.processoId).all()]

@router.post("/v1/lex/prazos", status_code=201)
@router.post("/k1/lex/prazos", status_code=201)
def create_prazo(body: PrazoIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    _prazo_query(db, payload)
    conditions = ["id = :pid", "tenant_id = :tid"]
    params = {"pid": body.processoId, "tid": payload.get("tenant_id")}
    if payload.get("role") == "advogado":
        conditions.extend(["advogado_id = :user_id", "user_id = :user_id"])
        params["user_id"] = payload.get("sub")
    processo = db.execute(text(
        "SELECT id, advogado_id, escritorio_id FROM processos WHERE " + " AND ".join(conditions)
    ), params).first()
    if not processo:
        raise HTTPException(404, "Processo não encontrado")
    p = Prazo(tenant_id=payload["tenant_id"], user_id=payload["sub"], escritorio_id=processo.escritorio_id,
              processo_id=body.processoId, advogado_id=processo.advogado_id, titulo=body.titulo,
              descricao=body.descricao, data_vencimento=body.dataVencimento)
    db.add(p); db.commit(); db.refresh(p)
    return _to_dict(p)

@router.post("/v1/lex/prazos/update")
@router.post("/k1/lex/prazos/update")
def update_prazo(body: PrazoUpdate, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    p = _prazo_query(db, payload).filter_by(id=body.id).first()
    if not p:
        raise HTTPException(404, "Não encontrado")
    data = body.model_dump(exclude_none=True, exclude={"id"})
    if "dataVencimento" in data:
        p.data_vencimento = data.pop("dataVencimento")
    for k, v in data.items():
        setattr(p, k, v)
    p.updated_at = datetime.utcnow()
    db.commit(); db.refresh(p)
    return _to_dict(p)

@router.post("/v1/lex/prazos/delete")
@router.post("/k1/lex/prazos/delete")
def delete_prazo(body: PrazoDeleteIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    p = _prazo_query(db, payload).filter_by(id=body.id).first()
    if not p:
        raise HTTPException(404, "Não encontrado")
    db.delete(p); db.commit()
    return {"ok": True}
