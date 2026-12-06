import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from app.api.schemas.audiencia_schema import AudienciaDeleteIn, AudienciaIn, AudienciaUpdateIn
from app.infrastructure.database.models import Audiencia, ProcessOwnership
from app.infrastructure.database.session import get_db
from app.infrastructure.security.auth import verify_token
router = APIRouter()
_FIELDS = {"processoId": "processo_id", "processoTitulo": "processo_titulo", "dataHora": "data_hora"}

def _to_dict(row: Audiencia) -> dict:
    return {"id": row.id, "tenantId": row.tenant_id, "userId": row.user_id, "processoId": row.processo_id or "", "processoTitulo": row.processo_titulo, "tipo": row.tipo, "dataHora": row.data_hora, "local": row.local, "juiz": row.juiz, "partes": row.partes, "observacoes": row.observacoes, "roteiro": row.roteiro, "status": row.status, "createdAt": row.created_at.isoformat(), "updatedAt": row.updated_at.isoformat()}

def _scoped_query(db: Session, payload: dict):
    tenant_id = payload["tenant_id"]
    query = db.query(Audiencia).filter(Audiencia.tenant_id == tenant_id)
    if payload.get("role") == "advogado":
        owned = select(ProcessOwnership.id).where(ProcessOwnership.tenant_id == tenant_id, ProcessOwnership.advogado_id == payload["sub"], ProcessOwnership.user_id == payload["sub"])
        query = query.filter(or_(Audiencia.user_id == payload["sub"], Audiencia.processo_id.in_(owned)))
    return query

def _validate_process(db: Session, process_id: str | None, payload: dict) -> None:
    if not process_id: return
    query = db.query(ProcessOwnership).filter_by(id=process_id, tenant_id=payload["tenant_id"])
    if payload.get("role") == "advogado": query = query.filter_by(advogado_id=payload["sub"], user_id=payload["sub"])
    if not query.first(): raise HTTPException(status_code=404, detail="Processo não encontrado no escopo autorizado")

@router.get("/v1/lex/audiencias")
@router.get("/k1/lex/audiencias")
def list_audiencias(db: Session = Depends(get_db), payload=Depends(verify_token)):
    rows = _scoped_query(db, payload).order_by(Audiencia.data_hora.asc()).all()
    return [_to_dict(row) for row in rows]

@router.post("/v1/lex/audiencias", status_code=201)
@router.post("/k1/lex/audiencias", status_code=201)
def create_audiencia(body: AudienciaIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    data = body.model_dump()
    processo_id = data["processoId"] or None
    _validate_process(db, processo_id, payload)
    row = Audiencia(id=str(uuid.uuid4()), tenant_id=payload["tenant_id"], user_id=payload["sub"], processo_id=processo_id, processo_titulo=data["processoTitulo"], tipo=data["tipo"], data_hora=data["dataHora"], local=data["local"], juiz=data["juiz"], partes=data["partes"], observacoes=data["observacoes"], roteiro=data["roteiro"], status=data["status"] or "agendada")
    db.add(row); db.commit(); db.refresh(row)
    return _to_dict(row)

@router.post("/v1/lex/audiencias/update")
@router.post("/k1/lex/audiencias/update")
def update_audiencia(body: AudienciaUpdateIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _scoped_query(db, payload).filter_by(id=body.id).first()
    if not row: raise HTTPException(status_code=404, detail="Audiência não encontrada")
    data = body.model_dump(exclude_unset=True, exclude={"id"})
    if "processoId" in data: _validate_process(db, data["processoId"] or None, payload)
    for name, value in data.items():
        if name in {"juiz", "partes", "observacoes", "roteiro"} and not value: value = None
        setattr(row, _FIELDS.get(name, name), value)
    db.commit(); db.refresh(row)
    return _to_dict(row)

@router.post("/v1/lex/audiencias/delete")
@router.post("/k1/lex/audiencias/delete")
def delete_audiencia(body: AudienciaDeleteIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _scoped_query(db, payload).filter_by(id=body.id).first()
    if not row: raise HTTPException(status_code=404, detail="Audiência não encontrada")
    db.delete(row); db.commit()
    return {"ok": True}
