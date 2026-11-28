from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import auth_guard
from app.api.schemas.honorario_schema import (
    HonorarioDeleteIn,
    HonorarioGetIn,
    HonorarioIn,
    HonorarioUpdate,
)
from app.application.use_cases.financial_dashboard import calculate_totals
from app.application.use_cases.honorario_presenter import _to_dict
from app.domain.entities.honorario_status import StatusEnum
from app.infrastructure.database.models.honorario_model import Honorario
from app.infrastructure.database.session import get_db

router = APIRouter()
STAFF_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def _require_finance_staff(payload: dict) -> None:
    if payload.get("role") not in STAFF_ROLES:
        raise HTTPException(403, "Acesso negado")


def _honorario_query(db: Session, payload: dict):
    _require_finance_staff(payload)
    query = db.query(Honorario).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.filter_by(advogado_id=payload.get("sub"))
    return query


def _process_for_honorario(db: Session, body: HonorarioIn, payload: dict):
    _require_finance_staff(payload)
    role = payload.get("role")
    conditions = ["id = :process_id", "tenant_id = :tenant_id"]
    params = {"process_id": body.processoId, "tenant_id": payload.get("tenant_id")}
    if role == "advogado":
        conditions.extend(["advogado_id = :user_id", "user_id = :user_id"])
        params["user_id"] = payload.get("sub")

    process = db.execute(
        text(
            "SELECT id, advogado_id, escritorio_id, cliente_id FROM processos WHERE "
            + " AND ".join(conditions)
        ),
        params,
    ).first()
    if not process or process[3] != body.clienteId:
        raise HTTPException(404, "Processo ou cliente não encontrado no escopo autorizado")

    client_conditions = ["id = :client_id", "tenant_id = :tenant_id"]
    client_params = {"client_id": body.clienteId, "tenant_id": payload.get("tenant_id")}
    if role == "advogado":
        client_conditions.append("advogado_id = :user_id")
        client_params["user_id"] = payload.get("sub")
    client = db.execute(
        text("SELECT id FROM clientes WHERE " + " AND ".join(client_conditions)),
        client_params,
    ).first()
    if not client:
        raise HTTPException(404, "Processo ou cliente não encontrado no escopo autorizado")
    return process


@router.get("/v1/lex/financeiro")
@router.get("/k1/lex/financeiro")
def list_honorarios(db: Session = Depends(get_db), payload=Depends(auth_guard)):
    return [_to_dict(h) for h in _honorario_query(db, payload).all()]


@router.get("/v1/lex/financeiro/dashboard")
@router.get("/k1/lex/financeiro/dashboard")
def dashboard(db: Session = Depends(get_db), payload=Depends(auth_guard)):
    return calculate_totals(_honorario_query(db, payload).all())


@router.post("/v1/lex/financeiro/get")
@router.post("/k1/lex/financeiro/get")
def get_honorario(body: HonorarioGetIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    honorario = _honorario_query(db, payload).filter_by(id=body.id).first()
    if not honorario:
        raise HTTPException(404, "Não encontrado")
    return _to_dict(honorario)


@router.post("/v1/lex/financeiro", status_code=201)
@router.post("/k1/lex/financeiro", status_code=201)
def create_honorario(body: HonorarioIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    process = _process_for_honorario(db, body, payload)
    honorario = Honorario(
        tenant_id=payload["tenant_id"],
        user_id=payload["sub"],
        escritorio_id=process[2],
        processo_id=body.processoId,
        cliente_id=body.clienteId,
        advogado_id=process[1],
        descricao=body.descricao,
        valor_centavos=body.valorCentavos,
        data_vencimento=body.dataVencimento,
    )
    db.add(honorario)
    db.commit()
    db.refresh(honorario)
    return _to_dict(honorario)


@router.post("/v1/lex/financeiro/update")
@router.post("/k1/lex/financeiro/update")
def update_honorario(body: HonorarioUpdate, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    honorario = _honorario_query(db, payload).filter_by(id=body.id).first()
    if not honorario:
        raise HTTPException(404, "Não encontrado")
    data = body.model_dump(exclude_none=True, exclude={"id"})
    mapping = {
        "valorCentavos": "valor_centavos",
        "dataVencimento": "data_vencimento",
        "dataPagamento": "data_pagamento",
    }
    for key, value in data.items():
        setattr(honorario, mapping.get(key, key), value)
    honorario.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(honorario)
    return _to_dict(honorario)


@router.post("/v1/lex/financeiro/delete")
@router.post("/k1/lex/financeiro/delete")
def delete_honorario(body: HonorarioDeleteIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    honorario = _honorario_query(db, payload).filter_by(id=body.id).first()
    if not honorario:
        raise HTTPException(404, "Não encontrado")
    db.delete(honorario)
    db.commit()
    return {"ok": True}
