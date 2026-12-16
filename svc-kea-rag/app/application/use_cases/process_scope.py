from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session


def ensure_processo_in_scope(db: Session, processo_id: str, payload: dict) -> None:
    """Confirma que o processo existe no tenant e está acessível ao papel do solicitante.

    Mesma regra de svc-processos: admin vê todo o tenant; advogado só vê processos em que é o responsável.
    """
    role = payload.get("role")
    if role not in ("admin", "advogado"):
        raise HTTPException(403, "Acesso negado")
    sql = "SELECT id FROM processos WHERE id = :processo_id AND tenant_id = :tenant_id"
    params = {"processo_id": processo_id, "tenant_id": payload.get("tenant_id")}
    if role == "advogado":
        sql += " AND advogado_id = :user_id"
        params["user_id"] = payload.get("sub")
    if db.execute(text(sql), params).first() is None:
        raise HTTPException(404, "Processo nao encontrado")
