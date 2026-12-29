import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas.atendimento_schema import AtendimentoCreateIn
from app.infrastructure.database.models import Atendimento
from app.infrastructure.database.session import get_db
from app.infrastructure.security.auth import verify_token

router = APIRouter()
LIST_LIMIT = 200


def _advogado_payload(payload=Depends(verify_token)) -> dict:
    if payload.get("role") != "advogado":
        raise HTTPException(status_code=403, detail="Atendimento disponível apenas para advogados")
    return payload


def _to_utc_naive(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _utc_iso(value: datetime) -> str:
    # Valores são gravados em UTC sem fuso; a resposta devolve com "Z" para o cliente converter corretamente.
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def _atendimento_to_dict(row: Atendimento) -> dict:
    return {
        "id": row.id,
        "nome": row.nome,
        "telefone": row.telefone,
        "horario": _utc_iso(row.horario),
        "descricao": row.descricao,
        "criadoEm": _utc_iso(row.created_at),
    }


@router.get("/v1/lex/atendimentos")
@router.get("/k1/lex/atendimentos")
def list_atendimentos(db: Session = Depends(get_db), payload=Depends(_advogado_payload)):
    rows = (
        db.query(Atendimento)
        .filter_by(tenant_id=payload["tenant_id"], user_id=payload["sub"])
        .order_by(Atendimento.horario.desc())
        .limit(LIST_LIMIT)
        .all()
    )
    return [_atendimento_to_dict(row) for row in rows]


@router.post("/v1/lex/atendimentos", status_code=201)
@router.post("/k1/lex/atendimentos", status_code=201)
def create_atendimento(body: AtendimentoCreateIn, db: Session = Depends(get_db), payload=Depends(_advogado_payload)):
    row = Atendimento(
        id=str(uuid.uuid4()),
        tenant_id=payload["tenant_id"],
        user_id=payload["sub"],
        nome=body.nome,
        telefone=body.telefone,
        horario=_to_utc_naive(body.horario),
        descricao=body.descricao,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _atendimento_to_dict(row)
