import httpx

from fastapi import APIRouter

from app.legacy_context import (
    ASAAS_BASE,
    Cobranca,
    Depends,
    HTTPException,
    HistoricoCobranca,
    KEALEX_ASAAS_API_KEY,
    PagamentoIn,
    Session,
    _cobranca_to_dict,
    _digits,
    datetime,
    get_db,
    uuid,
    verify_token,
)
from app.api.schemas.schemas import CriarClientePagadorIn

router = APIRouter()
_INTERNAL_BILLING_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def _require_internal_billing_role(payload=Depends(verify_token)):
    if payload.get("role") not in _INTERNAL_BILLING_ROLES:
        raise HTTPException(403, "Acesso negado")
    return payload


@router.post("/v1/lex/cobrancas/pagador")
@router.post("/k1/lex/cobrancas/pagador")
def criar_cliente_pagador(body: CriarClientePagadorIn, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    tenant_id = payload.get("tenant_id")
    cobranca = db.query(Cobranca).filter_by(id=body.cobrancaId, tenant_id=tenant_id).first()
    if not cobranca:
        raise HTTPException(404, "Cobranca nao encontrada")
    if cobranca.status in ("pago", "cancelado"):
        raise HTTPException(400, "Cobranca encerrada nao aceita pagador")
    cpf_cnpj = _digits(body.cpfCnpj)
    if len(cpf_cnpj) not in (11, 14):
        raise HTTPException(400, "CPF/CNPJ invalido")
    if not KEALEX_ASAAS_API_KEY:
        raise HTTPException(500, "KEALEX_ASAAS_API_KEY nao configurada")

    headers = {"accept": "application/json", "content-type": "application/json",
               "access_token": KEALEX_ASAAS_API_KEY, "User-Agent": "HubKealex/2.0.0"}
    try:
        lookup = httpx.get(f"{ASAAS_BASE}/customers", params={"cpfCnpj": cpf_cnpj, "limit": 10}, headers=headers, timeout=15)
        if lookup.status_code != 200:
            raise HTTPException(502, "Nao foi possivel consultar o pagador no gateway")
        customer = next((item for item in lookup.json().get("data", []) if _digits(item.get("cpfCnpj", "")) == cpf_cnpj), None)
        if customer:
            return {"customerId": customer["id"]}
        created = httpx.post(f"{ASAAS_BASE}/customers", json={
            "name": body.name.strip(), "email": str(body.email), "cpfCnpj": cpf_cnpj,
            "postalCode": _digits(body.postalCode), "addressNumber": body.addressNumber.strip(),
            "phone": _digits(body.phone or "") or None,
        }, headers=headers, timeout=15)
    except httpx.RequestError:
        raise HTTPException(502, "Erro ao conectar com gateway de pagamento")
    if created.status_code not in (200, 201):
        raise HTTPException(502, "Gateway recusou o cadastro do pagador")
    return {"customerId": created.json().get("id")}


@router.get("/v1/lex/cobrancas")
@router.get("/k1/lex/cobrancas")
def list_cobrancas(db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    tenant_id = payload.get("tenant_id")
    cobrancas = db.query(Cobranca).filter_by(tenant_id=tenant_id).order_by(Cobranca.created_at.desc()).all()
    return [_cobranca_to_dict(c) for c in cobrancas]


@router.post("/v1/lex/cobrancas", status_code=201)
@router.post("/k1/lex/cobrancas", status_code=201)
def create_cobranca(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    tenant_id = payload.get("tenant_id")
    c = Cobranca(
        id=str(uuid.uuid4()), tenant_id=tenant_id, user_id=payload["sub"],
        processo_id=body.get("processoId"), cliente_id=body.get("clienteId"),
        valor_centavos=body.get("valorCentavos"), status="pendente", fase_atual=0,
        data_vencimento=datetime.fromisoformat(body["dataVencimento"]) if body.get("dataVencimento") else None,
    )
    db.add(c)
    db.flush()
    db.add(HistoricoCobranca(id=str(uuid.uuid4()), cobranca_id=c.id, acao="criada", status_novo="pendente", observacao="Cobrança criada"))
    db.commit()
    db.refresh(c)
    return _cobranca_to_dict(c)


@router.post("/v1/lex/cobrancas/get")
@router.post("/k1/lex/cobrancas/get")
def get_cobranca(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    c = db.query(Cobranca).filter_by(id=body.get("id"), tenant_id=payload.get("tenant_id")).first()
    if not c: raise HTTPException(404, "Cobrança não encontrada")
    return _cobranca_to_dict(c)


@router.post("/v1/lex/cobrancas/proxima-fase")
@router.post("/k1/lex/cobrancas/proxima-fase")
def cobranca_proxima_fase(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    c = db.query(Cobranca).filter_by(id=body.get("id"), tenant_id=payload.get("tenant_id")).first()
    if not c: raise HTTPException(404, "Cobrança não encontrada")
    if c.status in ("pago", "cancelado"): raise HTTPException(400, f"Status {c.status} não permite avançar fase")
    fases_labels = ["Pendente", "Aguardando Pagamento", "Vencida", "Em Cobrança", "Pago"]
    fase_ant = c.fase_atual
    c.fase_atual = min(c.fase_atual + 1, len(fases_labels) - 1)
    c.updated_at = datetime.utcnow()
    db.add(HistoricoCobranca(id=str(uuid.uuid4()), cobranca_id=c.id, acao="fase_avancada",
        fase_anterior=fase_ant, fase_nova=c.fase_atual,
        observacao=f"Avançado de {fases_labels[fase_ant]} para {fases_labels[c.fase_atual]}"))
    db.commit()
    return _cobranca_to_dict(c)


@router.post("/v1/lex/cobrancas/marcar-pago")
@router.post("/k1/lex/cobrancas/marcar-pago")
def cobranca_marcar_pago(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    c = db.query(Cobranca).filter_by(id=body.get("id"), tenant_id=payload.get("tenant_id")).first()
    if not c: raise HTTPException(404, "Cobrança não encontrada")
    if c.status == "cancelado": raise HTTPException(400, "Cobrança cancelada não pode ser paga")
    status_ant = c.status
    c.status, c.fase_atual, c.data_pagamento, c.updated_at = "pago", 4, datetime.utcnow(), datetime.utcnow()
    db.add(HistoricoCobranca(id=str(uuid.uuid4()), cobranca_id=c.id, acao="marcado_pago",
        status_anterior=status_ant, status_novo="pago", observacao=body.get("observacao", "Marcado como pago")))
    db.commit()
    return _cobranca_to_dict(c)


@router.post("/v1/lex/cobrancas/cancelar")
@router.post("/k1/lex/cobrancas/cancelar")
def cobranca_cancelar(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    c = db.query(Cobranca).filter_by(id=body.get("id"), tenant_id=payload.get("tenant_id")).first()
    if not c: raise HTTPException(404, "Cobrança não encontrada")
    if c.status == "pago": raise HTTPException(400, "Cobrança paga não pode ser cancelada")
    status_ant = c.status
    motivo = body.get("motivo", "Cancelado pelo usuário")
    c.status, c.motivo_cancelamento, c.updated_at = "cancelado", motivo, datetime.utcnow()
    db.add(HistoricoCobranca(id=str(uuid.uuid4()), cobranca_id=c.id, acao="cancelada",
        status_anterior=status_ant, status_novo="cancelado", observacao=motivo))
    db.commit()
    return _cobranca_to_dict(c)


@router.post("/v1/lex/cobrancas/timeline")
@router.post("/k1/lex/cobrancas/timeline")
def cobranca_timeline(body: dict, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    c = db.query(Cobranca).filter_by(id=body.get("id"), tenant_id=payload.get("tenant_id")).first()
    if not c: raise HTTPException(404, "Cobrança não encontrada")
    historico = db.query(HistoricoCobranca).filter_by(cobranca_id=c.id).order_by(HistoricoCobranca.created_at).all()
    fases = [{"ordem": i, "label": l, "descricao": d} for i, (l, d) in enumerate([
        ("Pendente", "Aguardando processamento"),
        ("Aguardando Pagamento", "Aguardando confirmação"),
        ("Vencida", "Prazo de pagamento vencido"),
        ("Em Cobrança", "Cobrança ativa em andamento"),
        ("Pago", "Pagamento recebido com sucesso"),
    ])]
    proximas_acoes = []
    if c.status not in ("pago", "cancelado"):
        proximas_acoes = [
            {"acao": "proxima_fase", "label": "Próxima Fase", "descricao": "Avançar fase de cobrança"},
            {"acao": "marcar_pago", "label": "Marcar como Pago", "descricao": "Registrar pagamento"},
            {"acao": "cancelar", "label": "Cancelar", "descricao": "Cancelar cobrança"},
        ]
    return {
        "cobranca_id": c.id, "status_atual": c.status, "fase_atual": c.fase_atual,
        "valor_centavos": c.valor_centavos,
        "data_vencimento": c.data_vencimento.isoformat() if c.data_vencimento else None,
        "data_pagamento": c.data_pagamento.isoformat() if c.data_pagamento else None,
        "fases": fases,
        "timeline": [{
            "id": h.id, "acao": h.acao, "fase_anterior": h.fase_anterior, "fase_nova": h.fase_nova,
            "status_anterior": h.status_anterior, "status_novo": h.status_novo,
            "observacao": h.observacao, "data": h.created_at.isoformat()
        } for h in historico],
        "proximas_acoes": proximas_acoes,
    }


@router.post("/v1/lex/cobrancas/pagamento")
@router.post("/k1/lex/cobrancas/pagamento")
def criar_pagamento(body: PagamentoIn, db: Session = Depends(get_db), payload=Depends(_require_internal_billing_role)):
    if body.billingType not in ("CREDIT_CARD", "PIX"):
        raise HTTPException(400, "billingType invalido. Use 'CREDIT_CARD' ou 'PIX'")
    if body.creditCardToken or body.creditCard or body.creditCardHolderInfo:
        raise HTTPException(400, "Dados de cartao nao sao aceitos. Use checkout hospedado pelo Asaas.")
    if not KEALEX_ASAAS_API_KEY:
        raise HTTPException(500, "KEALEX_ASAAS_API_KEY nao configurada")

    tenant_id = payload.get("tenant_id")
    c = db.query(Cobranca).filter_by(id=body.cobrancaId, tenant_id=tenant_id).first()
    if not c:
        raise HTTPException(404, "Cobranca nao encontrada")
    if c.status in ("pago", "cancelado"):
        raise HTTPException(400, f"Cobranca com status '{c.status}' nao pode ser paga")

    due_date = c.data_vencimento.date().isoformat() if c.data_vencimento else datetime.utcnow().date().isoformat()
    payload_asaas = {
        "billingType": body.billingType,
        "customer": body.customer,
        "value": round(c.valor_centavos / 100, 2),
        "dueDate": due_date,
        "description": body.description or f"Cobranca {c.id}",
        "externalReference": c.id,
    }

    try:
        resp = httpx.post(
            f"{ASAAS_BASE}/payments",
            json=payload_asaas,
            headers={"accept": "application/json", "content-type": "application/json",
                     "access_token": KEALEX_ASAAS_API_KEY, "User-Agent": "HubKealex/1.0.0"},
            timeout=15,
        )
    except httpx.RequestError as e:
        raise HTTPException(502, "Erro ao conectar com gateway de pagamento")

    if resp.status_code not in (200, 201):
        raise HTTPException(502, "Gateway de pagamento recusou a transacao")

    asaas_data = resp.json()
    status_ant = c.status
    c.status = "aguardando_pagamento"
    c.fase_atual = max(c.fase_atual, 1)
    c.updated_at = datetime.utcnow()
    db.add(HistoricoCobranca(
        id=str(uuid.uuid4()), cobranca_id=c.id, acao="pagamento_iniciado",
        status_anterior=status_ant, status_novo="aguardando_pagamento",
        observacao=f"billingType={body.billingType}, asaas_id={asaas_data.get('id')}",
    ))
    db.commit()
    return {
        "cobrancaId": c.id,
        "asaasId": asaas_data.get("id"),
        "billingType": asaas_data.get("billingType"),
        "status": asaas_data.get("status"),
        "value": asaas_data.get("value"),
        "dueDate": asaas_data.get("dueDate"),
        "invoiceUrl": asaas_data.get("invoiceUrl"),
        "pixQrCodeUrl": asaas_data.get("pixQrCodeUrl"),
        "bankSlipUrl": asaas_data.get("bankSlipUrl"),
    }
