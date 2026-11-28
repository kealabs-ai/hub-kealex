from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session


from app.infrastructure.database.models.cobranca_model import Cobranca


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def build_asaas_payload(body, cobranca):
    payload = {
        "billingType": body.billingType,
        "customer": body.customer.strip(),
        "value": round(cobranca.valor_centavos / 100, 2),
        "dueDate": cobranca.data_vencimento.date().isoformat()
        if cobranca.data_vencimento
        else now_utc().date().isoformat(),
        "description": body.description or f"Cobranca {cobranca.id}",
        "externalReference": cobranca.id,
    }
    # Nunca encaminha PAN/CVV pelo Kealex. O Asaas coleta os dados no invoiceUrl.
    return payload


def serialize_charge(charge: Cobranca):
    phases = ["Pendente", "Aguardando Pagamento", "Vencida", "Em Cobranca", "Pago"]
    return {
        "id": charge.id,
        "tenantId": charge.tenant_id,
        "processoId": charge.processo_id,
        "clienteId": charge.cliente_id,
        "valorCentavos": charge.valor_centavos,
        "status": charge.status,
        "faseAtual": charge.fase_atual,
        "faseLabel": phases[charge.fase_atual] if charge.fase_atual < len(phases) else "Desconhecida",
        "dataVencimento": charge.data_vencimento.isoformat() if charge.data_vencimento else None,
        "dataPagamento": charge.data_pagamento.isoformat() if charge.data_pagamento else None,
        "motivoCancelamento": charge.motivo_cancelamento,
        "createdAt": charge.created_at.isoformat(),
        "updatedAt": charge.updated_at.isoformat(),
    }


def get_next_actions(charge: Cobranca):
    if charge.status in ("pago", "cancelado"):
        return []
    return [
        {"acao": "proxima_fase", "label": "Proxima Fase", "descricao": "Avancar para a proxima fase de cobranca"},
        {"acao": "marcar_pago", "label": "Marcar como Pago", "descricao": "Registrar pagamento recebido"},
        {"acao": "cancelar", "label": "Cancelar", "descricao": "Cancelar esta cobranca"},
    ]

def validate_charge_scope(db: Session, payload: dict, process_id: str, client_id: str) -> None:
    """Ensure a charge can only link records visible in the caller's tenant/scope."""
    role = payload.get("role")
    if role not in {"admin", "escritorio", "advogado", "juridico"}:
        raise HTTPException(403, "Acesso negado")

    tenant_id = payload.get("tenant_id")
    user_id = payload.get("sub")
    if role == "advogado":
        process_query = text(
            "SELECT id, cliente_id FROM processos WHERE id = :resource_id AND tenant_id = :tenant_id "
            "AND advogado_id = :user_id AND user_id = :user_id"
        )
        client_query = text(
            "SELECT id FROM clientes WHERE id = :resource_id AND tenant_id = :tenant_id "
            "AND advogado_id = :user_id"
        )
        process_params = {"resource_id": process_id, "tenant_id": tenant_id, "user_id": user_id}
        client_params = {"resource_id": client_id, "tenant_id": tenant_id, "user_id": user_id}
    else:
        process_query = text(
            "SELECT id, cliente_id FROM processos WHERE id = :resource_id AND tenant_id = :tenant_id"
        )
        client_query = text(
            "SELECT id FROM clientes WHERE id = :resource_id AND tenant_id = :tenant_id"
        )
        process_params = {"resource_id": process_id, "tenant_id": tenant_id}
        client_params = {"resource_id": client_id, "tenant_id": tenant_id}

    process = db.execute(process_query, process_params).first()
    client = db.execute(client_query, client_params).first() if process else None
    if not process or not client or process[1] != client_id:
        raise HTTPException(404, "Resource not found in authorized scope")
