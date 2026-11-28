import httpx
import os
from urllib.parse import quote

from fastapi import APIRouter

from app.legacy_context import (
    ALGORITHM,
    ASAAS_BASE,
    AsaasWebhookEvent,
    AssinarIn,
    AssinarOut,
    AssinarPixIn,
    AssinarPixOut,
    AssinarPreviewOut,
    AuthUser,
    Depends,
    HTTPException,
    Header,
    HolderInfoIn,
    KEALEX_ASAAS_API_KEY,
    KEALEX_SECRET_KEY,
    LoginIn,
    PLANOS,
    PreRegisterIn,
    PreRegisterOut,
    RegisterIn,
    Request,
    RoleEnum,
    Session,
    TRIAL_DAYS,
    Tenant,
    Usuario,
    _calcular_valor,
    _digits,
    _hash,
    _json,
    _make_token,
    _verify,
    _verify_webhook_token,
    datetime,
    get_db,
    jwt,
    logging,
    timedelta,
    uuid,
    verify_identity_token,
    verify_checkout_token,
    verify_token,
)
from app.application.use_cases.kea_credits import apply_recharge_webhook

router = APIRouter()


@router.post("/k1/lex/auth/pre-register", response_model=PreRegisterOut, status_code=201)
def pre_register(body: PreRegisterIn, db: Session = Depends(get_db)):
    if len(body.senha) < 6:
        raise HTTPException(400, "Senha deve ter no minimo 6 caracteres")
    if db.query(Usuario).filter_by(email=body.email).first():
        raise HTTPException(409, "E-mail ja cadastrado.")
    slug = body.email.split("@")[0].lower().replace(".", "-")[:80]
    base_slug, counter = slug, 1
    while db.query(Tenant).filter_by(slug=slug).first():
        slug = f"{base_slug}-{counter}"; counter += 1
    now = datetime.utcnow()
    tenant = Tenant(nome=body.nome, slug=slug, plano="trial",
                    trial_started_at=now, trial_expires_at=now + timedelta(days=TRIAL_DAYS), ativo=True)
    db.add(tenant); db.flush()
    user = Usuario(tenant_id=tenant.id, nome=body.nome, email=body.email,
                   senha_hash=_hash(body.senha), role=RoleEnum.advogado, ativo=True)
    db.add(user); db.commit(); db.refresh(user)
    token = jwt.encode(
        {"sub": user.id, "role": user.role, "tenant_id": tenant.id,
         "exp": datetime.utcnow() + timedelta(hours=2), "pre": True},
        KEALEX_SECRET_KEY, ALGORITHM)
    return PreRegisterOut(userId=user.id, tenantId=tenant.id, token=token)


@router.post("/k1/lex/auth/criar-cliente-asaas")
def criar_cliente_asaas(body: HolderInfoIn, db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    if not ASAAS_BASE:
        raise HTTPException(503, "Integracao Asaas nao configurada")
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    customer_data = {k: v for k, v in {
        "name": body.name, "email": body.email, "cpfCnpj": _digits(body.cpfCnpj),
        "phone": _digits(body.phone), "mobilePhone": _digits(body.mobilePhone),
        "postalCode": _digits(body.postalCode), "addressNumber": body.addressNumber,
        "complement": body.addressComplement, "address": body.address,
        "province": body.neighborhood, "city": body.city,
    }.items() if v not in (None, "")}
    headers = {"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/1.0.0"}
    try:
        if tenant.asaas_customer_id:
            resp = httpx.put(f"{ASAAS_BASE}/customers/{tenant.asaas_customer_id}", json=customer_data, headers=headers, timeout=15)
        else:
            resp = httpx.post(f"{ASAAS_BASE}/customers", json=customer_data, headers=headers, timeout=15)
        if resp.status_code not in (200, 201):
            raise HTTPException(422, "Asaas recusou os dados do titular. Confira e tente novamente.")
        customer_id = tenant.asaas_customer_id or resp.json().get("id")
        tenant.asaas_customer_id = customer_id
        tenant.billing_name = body.name
        tenant.billing_email = body.email
        tenant.billing_cpf_cnpj = _digits(body.cpfCnpj)
        tenant.billing_phone = _digits(body.phone)
        tenant.billing_mobile_phone = _digits(body.mobilePhone)
        tenant.billing_postal_code = _digits(body.postalCode)
        tenant.billing_address = body.address
        tenant.billing_address_number = body.addressNumber
        tenant.billing_complement = body.addressComplement
        tenant.billing_neighborhood = body.neighborhood
        tenant.billing_city = body.city
        tenant.billing_state = body.state
        db.commit()
        return {"customerId": customer_id}
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao conectar com Asaas")


@router.post("/k1/lex/auth/assinar/preview", response_model=AssinarPreviewOut)
def assinar_preview(body: AssinarIn, db: Session = Depends(get_db), payload=Depends(verify_identity_token)):
    plano_cfg = PLANOS.get(body.plano)
    if not plano_cfg: raise HTTPException(400, f"Plano invalido: {body.plano}")
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    if tenant.asaas_customer_id != body.asaasCustomerId:
        raise HTTPException(403, "Cliente Asaas nao vinculado a esta conta")
    valor_mensal = plano_cfg["value"]
    valor_total, _ = _calcular_valor(valor_mensal, body.periodicidade)
    desconto = round(valor_mensal * (3 if body.periodicidade == "trimestral" else 1) - valor_total, 2)
    now = datetime.utcnow()
    next_due = tenant.trial_expires_at.strftime("%Y-%m-%d") if tenant.plano == "trial" and tenant.trial_expires_at and tenant.trial_expires_at > now else (now + timedelta(days=1)).strftime("%Y-%m-%d")
    cartao_final = "****"
    mensagem = (
        f"Voce esta contratando o {plano_cfg['description']} no ciclo {'trimestral com 5% de desconto' if body.periodicidade == 'trimestral' else 'mensal'}. "
        f"O valor de R$ {valor_total:.2f} sera cobrado em {next_due}. "
        f"Os dados de pagamento serao informados no checkout hospedado pelo Asaas."
    )
    return AssinarPreviewOut(
        plano=body.plano, descricaoPlano=plano_cfg["description"],
        periodicidade=body.periodicidade, valorMensal=valor_mensal,
        valorTotal=valor_total, desconto=desconto, nextDueDate=next_due,
        titular="", email="", cpfCnpj="",
        cartaoFinal=cartao_final, mensagem=mensagem,
    )


@router.post("/k1/lex/auth/assinar", response_model=AssinarOut)
def assinar(body: AssinarIn, db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    """Create a recurring subscription through Asaas-hosted checkout."""
    if not ASAAS_BASE:
        raise HTTPException(503, "Integracao Asaas nao configurada")
    plan_cfg = PLANOS.get(body.plano)
    if not plan_cfg:
        raise HTTPException(400, f"Plano invalido: {body.plano}")
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).with_for_update().first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")
    if tenant.asaas_customer_id != body.asaasCustomerId:
        raise HTTPException(403, "Cliente Asaas nao vinculado a esta conta")
    periodicidade = body.periodicidade or "mensal"
    if periodicidade not in ("mensal", "trimestral"):
        raise HTTPException(400, "Periodicidade invalida")
    if tenant.subscription_status in ("past_due", "pending") and tenant.asaas_subscription_id:
        if body.plano != tenant.subscription_plan:
            raise HTTPException(409, "Selecione o plano atual para regularizar a assinatura")
        try:
            overdue_response = httpx.get(
                f"{ASAAS_BASE}/payments", params={"subscription": tenant.asaas_subscription_id, "limit": 100},
                headers={"access_token": KEALEX_ASAAS_API_KEY, "User-Agent": "Kealex/2.0.0"}, timeout=15,
            )
        except httpx.RequestError:
            raise HTTPException(502, "Nao foi possivel consultar a cobranca pendente no Asaas")
        if overdue_response.status_code != 200:
            raise HTTPException(502, "Nao foi possivel consultar a cobranca pendente no Asaas")
        payments = [p for p in overdue_response.json().get("data", []) if p.get("status") in ("PENDING", "OVERDUE")]
        payments.sort(key=lambda item: item.get("dueDate", ""), reverse=True)
        payment = payments[0] if payments else {}
        if not payment.get("invoiceUrl"):
            raise HTTPException(422, "Nao encontramos um checkout hospedado para a cobranca pendente")
        plan = PLANOS.get(tenant.subscription_plan, plan_cfg)
        return AssinarOut(
            subscriptionId=tenant.asaas_subscription_id, checkoutUrl=payment["invoiceUrl"],
            plano=tenant.subscription_plan, periodicidade=periodicidade, status="PENDING",
            nextDueDate=payment.get("dueDate") or tenant.next_due_date or datetime.utcnow().strftime("%Y-%m-%d"),
            value=float(payment.get("value") or plan["value"]), valorMensal=plan["value"], desconto=0.0,
        )
    if tenant.subscription_status == "active" or tenant.asaas_subscription_id:
        raise HTTPException(409, "Existe assinatura ativa ou pendente vinculada a esta conta")
    cycle = "QUARTERLY" if periodicidade == "trimestral" else "MONTHLY"
    if tenant.asaas_checkout_id and (tenant.subscription_plan != body.plano or tenant.subscription_cycle != cycle):
        raise HTTPException(409, "Ja existe checkout pendente para outro plano ou periodicidade")
    app_url = os.getenv("KEALEX_PUBLIC_APP_URL", "").rstrip("/")
    if not app_url.startswith("https://"):
        raise HTTPException(503, "KEALEX_PUBLIC_APP_URL HTTPS precisa estar configurada")
    months = 3 if periodicidade == "trimestral" else 1
    discount = plan_cfg["value"] * months * 0.05 if periodicidade == "trimestral" else 0.0
    value = round(plan_cfg["value"] * months - discount, 2)
    next_due = datetime.utcnow().strftime("%Y-%m-%d")
    checkout_id = tenant.asaas_checkout_id
    if not checkout_id:
        checkout_payload = {
            "customer": body.asaasCustomerId,
            "billingTypes": ["CREDIT_CARD"], "chargeTypes": ["RECURRENT"],
            "minutesToExpire": 1440, "externalReference": tenant.id,
            "callback": {
                "successUrl": f"{app_url}/pagamento-pendente?checkout=retorno",
                "cancelUrl": f"{app_url}/assinatura?checkout=cancelado",
                "expiredUrl": f"{app_url}/assinatura?checkout=expirado",
            },
            "items": [{"name": plan_cfg["description"], "description": f"Assinatura {periodicidade}", "quantity": 1, "value": value}],
            "subscription": {"cycle": cycle, "nextDueDate": next_due},
        }
        try:
            response = httpx.post(
                f"{ASAAS_BASE}/checkouts", json=checkout_payload,
                headers={"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/2.0.0"}, timeout=30,
            )
        except httpx.RequestError as exc:
            raise HTTPException(502, f"Erro ao conectar ao Asaas ({type(exc).__name__})")
        if response.status_code not in (200, 201):
            raise HTTPException(502, "Asaas nao conseguiu criar o checkout recorrente")
        checkout_id = response.json().get("id")
        if not checkout_id:
            raise HTTPException(502, "Asaas criou checkout sem identificador")
        tenant.asaas_checkout_id = checkout_id
        tenant.subscription_plan = body.plano
        tenant.subscription_cycle = cycle
        tenant.subscription_status = "pending"
        tenant.updated_at = datetime.utcnow()
        db.commit()
    checkout_url = f"https://asaas.com/checkoutSession/show?id={quote(str(checkout_id))}"
    return AssinarOut(subscriptionId="", checkoutUrl=checkout_url, plano=body.plano,
                      periodicidade=periodicidade, status="PENDING", nextDueDate=next_due,
                      value=value, valorMensal=plan_cfg["value"], desconto=discount)
@router.post("/k1/lex/auth/assinar-pix", response_model=AssinarPixOut)
def assinar_pix(body: AssinarPixIn, db: Session = Depends(get_db), payload=Depends(verify_identity_token)):
    if not ASAAS_BASE:
        raise HTTPException(503, "Integracao Asaas nao configurada")
    plano_cfg = PLANOS.get(body.plano)
    if not plano_cfg: raise HTTPException(400, f"Plano invalido: {body.plano}")
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    if tenant.asaas_customer_id != body.asaasCustomerId:
        raise HTTPException(403, "Cliente Asaas nao vinculado a esta conta")
    if tenant.asaas_checkout_id:
        raise HTTPException(409, "Conclua ou aguarde a expiracao do checkout de cartao antes de iniciar PIX")
    if tenant.asaas_subscription_id and tenant.subscription_status in ("active", "past_due"):
        raise HTTPException(409, "Ja existe uma assinatura ativa vinculada a esta conta")
    valor_mensal = plano_cfg["value"]
    valor_total, installment_count = _calcular_valor(valor_mensal, body.periodicidade)
    desconto = round(valor_mensal * (3 if body.periodicidade == "trimestral" else 1) - valor_total, 2)
    now = datetime.utcnow()
    next_due = tenant.trial_expires_at.strftime("%Y-%m-%d") if tenant.plano == "trial" and tenant.trial_expires_at and tenant.trial_expires_at > now else (now + timedelta(days=1)).strftime("%Y-%m-%d")
    headers = {"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/1.0.0"}
    pix_payload = {
        "customer": body.asaasCustomerId, "billingType": "PIX",
        "nextDueDate": next_due, "value": valor_total, "cycle": "MONTHLY",
        "description": f"{plano_cfg['description']} ({'Trimestral' if body.periodicidade == 'trimestral' else 'Mensal'})",
    }
    if body.periodicidade == "trimestral":
        pix_payload["installmentCount"] = 3
        pix_payload["installmentValue"] = round(valor_total / 3, 2)
    try:
        # 1. Criar assinatura PIX
        resp = httpx.post(f"{ASAAS_BASE}/subscriptions", headers=headers, timeout=20, json=pix_payload)
        if resp.status_code not in (200, 201):
            raise HTTPException(422, "Asaas nao conseguiu criar a assinatura PIX.")
        subscription_id = resp.json()["id"]
        # 2. Buscar pagamento gerado
        resp = httpx.get(f"{ASAAS_BASE}/payments", headers=headers, timeout=15,
                         params={"subscription": subscription_id, "limit": 1})
        payments = resp.json().get("data", [])
        if not payments: raise HTTPException(422, "Nenhum pagamento gerado para a assinatura PIX")
        payment_id = payments[0]["id"]
        due_date = payments[0].get("dueDate", next_due)
        # 3. Buscar QR Code
        resp = httpx.get(f"{ASAAS_BASE}/payments/{payment_id}/pixQrCode", headers=headers, timeout=15)
        if resp.status_code != 200:
            raise HTTPException(422, "Nao foi possivel obter o QR Code PIX no Asaas.")
        qr_data = resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao conectar com Asaas")
    tenant.asaas_subscription_id = subscription_id
    tenant.subscription_plan = body.plano
    tenant.subscription_status = "pending"
    tenant.next_due_date = due_date
    tenant.updated_at = datetime.utcnow()
    if not tenant.ativo:
        tenant.ativo = True
        db.query(Usuario).filter_by(tenant_id=tenant.id).update({"ativo": True})
    db.commit()
    return AssinarPixOut(
        subscriptionId=subscription_id, plano=body.plano, periodicidade=body.periodicidade,
        status="PENDING", nextDueDate=due_date,
        value=valor_total, valorMensal=valor_mensal, desconto=desconto,
        pixQrCode=qr_data.get("encodedImage", ""),
        pixKey=qr_data.get("payload", ""),
        pixExpiresAt=qr_data.get("expirationDate") or (now + timedelta(hours=24)).isoformat(),
    )


@router.post("/k1/lex/auth/asaas-webhook")
async def asaas_webhook(
    request: Request,
    db: Session = Depends(get_db),
    access_token: str | None = Header(default=None, alias="asaas-access-token"),
):
    if not _verify_webhook_token(access_token):
        logging.warning("[WEBHOOK] Invalid authentication token")
        raise HTTPException(401, "Webhook nao autenticado")

    raw_body = await request.body()
    try:
        event = _json.loads(raw_body)
    except _json.JSONDecodeError:
        raise HTTPException(400, "Payload invalido")

    event_id   = event.get("id") or str(uuid.uuid4())
    event_name = event.get("event", "")

    # Ã¢â€â‚¬Ã¢â€â‚¬ IdempotÃƒÂªncia: ignora eventos jÃƒÂ¡ processados Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    if db.get(AsaasWebhookEvent, event_id):
        logging.info("[WEBHOOK] Evento duplicado ignorado")
        return {"ok": True, "duplicated": True}

    db.add(AsaasWebhookEvent(
        id=event_id,
        event=event_name,
    ))

    # Ã¢â€â‚¬Ã¢â€â‚¬ Extrai subscription_id Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    payment      = event.get("payment") or {}
    wallet_recharge_processed = apply_recharge_webhook(db, event_name, payment)
    subscription = event.get("subscription") or {}
    checkout = event.get("checkout") or {}
    tenant_ref = subscription.get("externalReference") or payment.get("externalReference") or checkout.get("externalReference")
    if event_name in ("CHECKOUT_CANCELED", "CHECKOUT_EXPIRED"):
        checkout_tenant = db.query(Tenant).filter_by(id=tenant_ref).first() if tenant_ref else None
        if not checkout_tenant and checkout.get("id"):
            checkout_tenant = db.query(Tenant).filter_by(asaas_checkout_id=checkout.get("id")).first()
        if checkout_tenant and checkout_tenant.asaas_checkout_id == checkout.get("id"):
            checkout_tenant.asaas_checkout_id = None
            checkout_tenant.updated_at = datetime.utcnow()
    if event_name == "SUBSCRIPTION_CREATED" and tenant_ref:
        checkout_tenant = db.query(Tenant).filter_by(id=tenant_ref).first()
        if (checkout_tenant and checkout_tenant.asaas_checkout_id
                and subscription.get("customer") == checkout_tenant.asaas_customer_id):
            checkout_tenant.asaas_subscription_id = subscription.get("id")
            checkout_tenant.asaas_checkout_id = None
            checkout_tenant.subscription_status = "pending"
            checkout_tenant.subscription_cycle = subscription.get("cycle") or checkout_tenant.subscription_cycle
            checkout_tenant.next_due_date = subscription.get("nextDueDate") or checkout_tenant.next_due_date
            checkout_tenant.updated_at = datetime.utcnow()
    subscription_id = (
        payment.get("subscription")
        or subscription.get("id")
        or payment.get("subscriptionId")
    )

    if not subscription_id:
        logging.info("[WEBHOOK] Evento sem assinatura ignorado")
        db.commit()
        return {"ok": True, "ignored": not wallet_recharge_processed, "walletRecharge": wallet_recharge_processed}

    tenant = db.query(Tenant).filter_by(asaas_subscription_id=subscription_id).first()
    if not tenant and tenant_ref:
        candidate = db.query(Tenant).filter_by(id=tenant_ref).first()
        customer_id = payment.get("customer") or subscription.get("customer")
        if (candidate and candidate.asaas_checkout_id
                and customer_id == candidate.asaas_customer_id):
            candidate.asaas_subscription_id = subscription_id
            candidate.asaas_checkout_id = None
            candidate.subscription_status = "pending"
            candidate.updated_at = datetime.utcnow()
            tenant = candidate
    if not tenant:
        logging.warning("[WEBHOOK] Assinatura sem tenant correspondente")
        db.commit()
        return {"ok": True, "tenant_not_found": True}

    logging.info("[WEBHOOK] Processando evento de assinatura")

    # Ã¢â€â‚¬Ã¢â€â‚¬ TransiÃƒÂ§ÃƒÂµes de estado Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬
    if event_name in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
        tenant.subscription_status = "active"
        tenant.plano = tenant.subscription_plan or tenant.plano
        tenant.ativo = True
        if payment.get("dueDate"):
            tenant.next_due_date = payment["dueDate"]
        db.query(Usuario).filter_by(tenant_id=tenant.id).update({"ativo": True})

    elif event_name == "PAYMENT_OVERDUE":
        tenant.subscription_status = "past_due"

    elif event_name in ("SUBSCRIPTION_DELETED", "PAYMENT_DELETED"):
        tenant.subscription_status = "canceled"
        tenant.ativo = False
        db.query(Usuario).filter_by(tenant_id=tenant.id).update({"ativo": False})

    elif event_name == "PAYMENT_REFUNDED":
        tenant.subscription_status = "inactive"

    elif event_name == "SUBSCRIPTION_UPDATED":
        if subscription.get("nextDueDate"):
            tenant.next_due_date = subscription["nextDueDate"]

    tenant.updated_at = datetime.utcnow()
    db.commit()
    logging.info("[WEBHOOK] Assinatura atualizada: status=%s plano=%s", tenant.subscription_status, tenant.plano)
    return {"ok": True}


@router.get("/k1/lex/auth/billing-status")
def billing_status(db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    now = datetime.utcnow()
    if not tenant.ativo:
        status = "inactive"
    elif tenant.plano == "trial":
        status = "trial_expired" if not tenant.trial_expires_at or tenant.trial_expires_at <= now else "trial"
    elif tenant.plano in ("starter", "professional", "enterprise"):
        status = tenant.subscription_status or "inactive"
    else:
        status = "inactive"
    return {"plano": tenant.subscription_plan if tenant.asaas_checkout_id else tenant.plano,
            "status": status, "subscriptionStatus": tenant.subscription_status,
            "nextDueDate": tenant.next_due_date,
            "trialExpiresAt": tenant.trial_expires_at.isoformat() if tenant.trial_expires_at else None,
            "periodicidade": "trimestral" if tenant.subscription_cycle == "QUARTERLY" else "mensal",
            "checkoutUrl": f"https://asaas.com/checkoutSession/show?id={quote(str(tenant.asaas_checkout_id))}" if tenant.asaas_checkout_id else None}


@router.get("/k1/lex/auth/billing-profile")
def billing_profile_v2(db: Session = Depends(get_db), payload=Depends(verify_identity_token)):
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    return {
        "name": tenant.billing_name or "",
        "email": tenant.billing_email or "",
        "cpfCnpj": tenant.billing_cpf_cnpj or "",
        "phone": tenant.billing_phone or "",
        "mobilePhone": tenant.billing_mobile_phone or "",
        "postalCode": tenant.billing_postal_code or "",
        "address": tenant.billing_address or "",
        "addressNumber": tenant.billing_address_number or "",
        "addressComplement": tenant.billing_complement or "",
        "neighborhood": tenant.billing_neighborhood or "",
        "city": tenant.billing_city or "",
        "state": tenant.billing_state or "",
    }


@router.patch("/k1/lex/auth/billing-profile")
def update_billing_profile(body: HolderInfoIn, db: Session = Depends(get_db), payload=Depends(verify_identity_token)):
    """Atualiza dados do titular sem criar novo registro."""
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant: raise HTTPException(404, "Tenant nao encontrado")
    if body.name: tenant.billing_name = body.name
    if body.email: tenant.billing_email = body.email
    if body.cpfCnpj: tenant.billing_cpf_cnpj = _digits(body.cpfCnpj)
    if body.phone: tenant.billing_phone = _digits(body.phone)
    if body.mobilePhone: tenant.billing_mobile_phone = _digits(body.mobilePhone)
    if body.postalCode: tenant.billing_postal_code = _digits(body.postalCode)
    if body.address: tenant.billing_address = body.address
    if body.addressNumber: tenant.billing_address_number = body.addressNumber
    if body.addressComplement is not None: tenant.billing_complement = body.addressComplement
    if body.neighborhood: tenant.billing_neighborhood = body.neighborhood
    if body.city: tenant.billing_city = body.city
    if body.state: tenant.billing_state = body.state
    tenant.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True}


@router.post("/auth/login", response_model=AuthUser)
@router.post("/k1/lex/auth/login", response_model=AuthUser)
def login(body: LoginIn, db: Session = Depends(get_db)):
    try:
        user = db.query(Usuario).filter_by(email=body.email, ativo=True).first()
        if not user or not _verify(body.senha, user.senha_hash):
            raise HTTPException(401, "Credenciais invÃƒÂ¡lidas")
        tenant = db.query(Tenant).filter_by(id=user.tenant_id).first()
        return AuthUser(
            id=user.id,
            nome=user.nome,
            email=user.email,
            role=user.role,
            tenantId=user.tenant_id,
            accessToken=_make_token(user),
            plano=tenant.plano if tenant else "trial",
            subscriptionStatus=tenant.subscription_status if tenant else None,
            trialStartedAt=tenant.trial_started_at.isoformat() if tenant and tenant.trial_started_at else None,
            trialExpiresAt=tenant.trial_expires_at.isoformat() if tenant and tenant.trial_expires_at else None,
            subscriptionExpiresAt=tenant.subscription_expires_at.isoformat() + "Z" if tenant and tenant.subscription_expires_at else None,
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"[LOGIN_ERROR] {type(e).__name__}")
        raise HTTPException(500, "Erro interno ao autenticar")


@router.post("/k1/lex/auth/register", response_model=AuthUser, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    cpf_cnpj = "".join(filter(str.isdigit, body.cpfCnpj or ""))
    if len(cpf_cnpj) not in (11, 14):
        raise HTTPException(400, "Informe um CPF ou CNPJ vÃƒÂ¡lido.")

    if db.query(Usuario).filter_by(email=body.email).first():
        raise HTTPException(409, "E-mail jÃƒÂ¡ cadastrado. Acesse /entrar para fazer login.")

    now  = datetime.utcnow()
    slug = body.email.split("@")[0].lower().replace(".", "-")[:80]
    base_slug, counter = slug, 1
    while db.query(Tenant).filter_by(slug=slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    tenant = Tenant(
        nome=body.nome,
        slug=slug,
        plano="trial",
        trial_started_at=now,
        trial_expires_at=now + timedelta(days=TRIAL_DAYS),
        email=body.email,
        whatsapp=body.whatsapp,
        billing_cpf_cnpj=cpf_cnpj,
        billing_mobile_phone="".join(filter(str.isdigit, body.whatsapp or "")),
        perfil=body.perfil,
    )
    db.add(tenant)
    db.flush()

    senha_temp = str(uuid.uuid4())[:8]
    user = Usuario(
        tenant_id=tenant.id,
        nome=body.nome,
        email=body.email,
        senha_hash=_hash(body.senha if body.senha else senha_temp),
        role=RoleEnum.advogado,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.refresh(tenant)

    print("[REGISTER] Trial tenant created")

    return AuthUser(
        id=user.id,
        nome=user.nome,
        email=user.email,
        role=user.role,
        tenantId=tenant.id,
        accessToken=_make_token(user),
        plano=tenant.plano,
        subscriptionStatus=tenant.subscription_status,
        trialStartedAt=tenant.trial_started_at.isoformat(),
        trialExpiresAt=tenant.trial_expires_at.isoformat(),
        subscriptionExpiresAt=tenant.subscription_expires_at.isoformat() + "Z" if tenant.subscription_expires_at else None,
    )


@router.get("/auth/me")
@router.get("/k1/lex/auth/me")
def me(payload=Depends(verify_token)):
    return payload
