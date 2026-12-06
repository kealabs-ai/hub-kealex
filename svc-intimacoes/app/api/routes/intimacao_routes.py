import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.schemas.intimacao_schema import IntimacaoIn, IntimacaoUpdateIn
from app.infrastructure.database.models import Intimacao, ProcessOwnership
from app.infrastructure.database.session import get_db
from app.infrastructure.security.auth import verify_token

router = APIRouter()
_UPDATE_FIELDS = {
    "processoId": "processo_id",
    "processoNumero": "processo_numero",
    "processoTitulo": "processo_titulo",
    "dataPublicacao": "data_publicacao",
    "resumoIA": "resumo_ia",
    "prazoCalculado": "prazo_calculado",
}
_NON_NULL_UPDATE_FIELDS = {"diario", "dataPublicacao", "conteudo", "status"}


def _intimacao_to_dict(row: Intimacao) -> dict:
    return {
        "id": row.id,
        "processoId": row.processo_id,
        "processoNumero": row.processo_numero,
        "processoTitulo": row.processo_titulo,
        "diario": row.diario,
        "dataPublicacao": row.data_publicacao,
        "conteudo": row.conteudo,
        "resumoIA": row.resumo_ia,
        "prazoCalculado": row.prazo_calculado,
        "status": row.status,
        "createdAt": row.created_at.isoformat(),
        "updatedAt": row.updated_at.isoformat(),
    }


def _scoped_query(db: Session, payload: dict):
    tenant_id = payload["tenant_id"]
    query = db.query(Intimacao).filter(Intimacao.tenant_id == tenant_id)
    if payload.get("role") == "advogado":
        owned_processes = select(ProcessOwnership.id).where(
            ProcessOwnership.tenant_id == tenant_id,
            ProcessOwnership.advogado_id == payload["sub"],
            ProcessOwnership.user_id == payload["sub"],
        )
        query = query.filter(
            or_(Intimacao.user_id == payload["sub"], Intimacao.processo_id.in_(owned_processes))
        )
    return query


def _validate_process(db: Session, process_id: str | None, payload: dict) -> None:
    if not process_id:
        return
    query = db.query(ProcessOwnership).filter_by(id=process_id, tenant_id=payload["tenant_id"])
    if payload.get("role") == "advogado":
        query = query.filter_by(advogado_id=payload["sub"], user_id=payload["sub"])
    if not query.first():
        raise HTTPException(status_code=404, detail="Processo não encontrado no escopo autorizado")


@router.get("/v1/lex/intimacoes")
@router.get("/k1/lex/intimacoes")
def list_intimacoes(db: Session = Depends(get_db), payload=Depends(verify_token)):
    rows = _scoped_query(db, payload).order_by(
        Intimacao.data_publicacao.desc(), Intimacao.created_at.desc()
    ).all()
    return [_intimacao_to_dict(row) for row in rows]


@router.post("/v1/lex/intimacoes", status_code=201)
@router.post("/k1/lex/intimacoes", status_code=201)
def create_intimacao(body: IntimacaoIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    data = body.model_dump()
    _validate_process(db, data.get("processoId"), payload)
    row = Intimacao(
        id=str(uuid.uuid4()),
        tenant_id=payload["tenant_id"],
        user_id=payload["sub"],
        processo_id=data["processoId"],
        processo_numero=data["processoNumero"],
        processo_titulo=data["processoTitulo"],
        diario=data["diario"].strip(),
        data_publicacao=data["dataPublicacao"],
        conteudo=data["conteudo"],
        resumo_ia=data["resumoIA"],
        prazo_calculado=data["prazoCalculado"],
        status=data["status"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _intimacao_to_dict(row)


@router.patch("/v1/lex/intimacoes/{intimacao_id}")
@router.patch("/k1/lex/intimacoes/{intimacao_id}")
def update_intimacao(
    intimacao_id: str,
    body: IntimacaoUpdateIn,
    db: Session = Depends(get_db),
    payload=Depends(verify_token),
):
    row = _scoped_query(db, payload).filter_by(id=intimacao_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Intimação não encontrada")
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Informe ao menos um campo para atualizar")
    if "processoId" in data:
        _validate_process(db, data["processoId"], payload)
    for field, value in data.items():
        if field in _NON_NULL_UPDATE_FIELDS and value is None:
            raise HTTPException(status_code=400, detail=f"O campo {field} não pode ser nulo")
        if field == "diario":
            value = value.strip()
        setattr(row, _UPDATE_FIELDS.get(field, field), value)
    db.commit()
    db.refresh(row)
    return _intimacao_to_dict(row)


@router.delete("/v1/lex/intimacoes/{intimacao_id}")
@router.delete("/k1/lex/intimacoes/{intimacao_id}")
def delete_intimacao(intimacao_id: str, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _scoped_query(db, payload).filter_by(id=intimacao_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Intimação não encontrada")
    db.delete(row)
    db.commit()
    return {"ok": True}
