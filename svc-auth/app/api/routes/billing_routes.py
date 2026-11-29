from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import os, hmac, uuid, httpx
from urllib.parse import quote
from jose import jwt
from app.core.config import KEALEX_SECRET_KEY, ALGORITHM, TRIAL_DAYS
from app.infrastructure.database.models.auth_models import Usuario, Tenant, Escritorio, AsaasWebhookEvent
from app.infrastructure.database.session import get_db
from app.infrastructure.security.jwt_provider import verify_checkout_token, verify_token
from app.application.use_cases.grant_subscription_period import grant_subscription_period
from app.application.use_cases.asaas_checkout import build_asaas_checkout_payload
from app.api.schemas.billing_schema import HolderInfoIn, AssinarIn, AssinarOut, AssinarPixIn, AssinarPixOut
from app.core.normalization import digits

router = APIRouter()

KEALEX_ASAAS_API_KEY = os.getenv("KEALEX_ASAAS_API_KEY", "")
ASAAS_BASE    = os.getenv("KEALEX_ASAAS_BASE_URL", "").rstrip("/")
if not ASAAS_BASE:
    raise RuntimeError("KEALEX_ASAAS_BASE_URL precisa estar configurada no ambiente")

PLANOS = {
    "starter":      {"value": 197.00, "description": "Plano Starter"},
    "professional": {"value": 397.00, "description": "Plano Professional"},
}


@router.post("/k1/lex/auth/assinar", response_model=AssinarOut)
def assinar(body: AssinarIn, db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    """Creates an Asaas-hosted recurring checkout; Kealex never receives card data."""
    plan = PLANOS.get(body.plano)
    if not plan:
        raise HTTPException(400, f"Plano invalido: {body.plano}. Use: {list(PLANOS.keys())}")
    tenant_id = payload.get("tenant_id")
    tenant = db.query(Tenant).filter_by(id=tenant_id).with_for_update().first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")
    user = db.query(Usuario).filter_by(id=payload.get("sub"), tenant_id=tenant_id).first()
    if not user or (not user.ativo and payload.get("pre") is not True):
        raise HTTPException(403, "Sessao nao autorizada para contratar")
    if tenant.asaas_customer_id != body.asaasCustomerId:
        raise HTTPException(403, "Cliente Asaas nao vinculado a esta conta")
    periodicidade = body.periodicidade or "mensal"
    if periodicidade not in ("mensal", "trimestral"):
        raise HTTPException(400, "Periodicidade invalida. Use mensal ou trimestral.")
    if tenant.subscription_status == "active":
        raise HTTPException(409, "Ja existe uma assinatura ativa vinculada a esta conta")
    if tenant.subscription_status in ("past_due", "pending") and tenant.asaas_subscription_id:
        if body.plano != tenant.subscription_plan or not tenant.asaas_subscription_id:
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
        plan = PLANOS.get(tenant.subscription_plan, PLANOS[body.plano])
        return AssinarOut(
            subscriptionId=tenant.asaas_subscription_id, checkoutUrl=payment["invoiceUrl"],
            plano=tenant.subscription_plan, periodicidade=periodicidade, status="PENDING",
            nextDueDate=payment.get("dueDate") or tenant.next_due_date or datetime.utcnow().strftime("%Y-%m-%d"),
            value=float(payment.get("value") or plan["value"]), valorMensal=plan["value"], desconto=0.0,
        )
    desired_cycle = "QUARTERLY" if periodicidade == "trimestral" else "MONTHLY"
    if tenant.asaas_checkout_id and (
        tenant.subscription_plan != body.plano or tenant.subscription_cycle != desired_cycle
    ):
        raise HTTPException(409, "Ja existe checkout pendente para outro plano ou periodicidade")

    app_url = os.getenv("KEALEX_PUBLIC_APP_URL", "").rstrip("/")
    if not app_url.startswith("https://"):
        raise HTTPException(503, "KEALEX_PUBLIC_APP_URL HTTPS precisa estar configurada para o checkout")
    checkout_id = tenant.asaas_checkout_id
    if not checkout_id:
        today = datetime.utcnow().strftime("%Y-%m-%d")
        checkout_payload = build_asaas_checkout_payload(tenant.id, body.asaasCustomerId, periodicidade, plan, app_url, today)
        try:
            response = httpx.post(
                f"{ASAAS_BASE}/checkouts", json=checkout_payload,
                headers={"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/2.0.0"},
                timeout=30,
            )
        except httpx.RequestError as exc:
            raise HTTPException(502, f"Erro de conexao com checkout Asaas ({type(exc).__name__})")
        if response.status_code not in (200, 201):
            raise HTTPException(502, "Asaas nao conseguiu criar o checkout recorrente")
        checkout_id = response.json().get("id")
        if not checkout_id:
            raise HTTPException(502, "Asaas criou checkout sem identificador")
        tenant.asaas_checkout_id = checkout_id
        tenant.subscription_plan = body.plano
        tenant.subscription_cycle = desired_cycle
        tenant.subscription_status = "pending"
        tenant.updated_at = datetime.utcnow()
        db.commit()

    months = 3 if periodicidade == "trimestral" else 1
    discount = plan["value"] * months * 0.05 if periodicidade == "trimestral" else 0.0
    value = round(plan["value"] * months - discount, 2)
    return AssinarOut(
        subscriptionId="", checkoutUrl=f"https://asaas.com/checkoutSession/show?id={quote(checkout_id)}",
        plano=body.plano, periodicidade=periodicidade, status="PENDING",
        nextDueDate=datetime.utcnow().strftime("%Y-%m-%d"), value=value,
        valorMensal=plan["value"], desconto=discount,
    )


@router.post("/k1/lex/auth/assinar-pix", response_model=AssinarPixOut)
def assinar_pix(body: AssinarPixIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    plano_cfg = PLANOS.get(body.plano)
    if not plano_cfg:
        raise HTTPException(400, f"Plano invalido: {body.plano}")
    periodicidade = body.periodicidade or "mensal"
    if periodicidade not in ("mensal", "trimestral"):
        raise HTTPException(400, "Periodicidade invalida. Use mensal ou trimestral.")

    tenant_id = payload.get("tenant_id")
    tenant = db.query(Tenant).filter_by(id=tenant_id).first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")
    if tenant.asaas_customer_id != body.asaasCustomerId:
        raise HTTPException(403, "Cliente Asaas nao vinculado a esta conta")
    if tenant.asaas_checkout_id:
        raise HTTPException(409, "Conclua ou aguarde a expiracao do checkout de cartao antes de iniciar PIX")
    if tenant.asaas_subscription_id and tenant.subscription_status in ("pending", "active"):
        raise HTTPException(409, "Ja existe uma assinatura vinculada a esta conta")

    meses = 3 if periodicidade == "trimestral" else 1
    desconto = plano_cfg["value"] * meses * 0.05 if periodicidade == "trimestral" else 0.0
    valor_total = round(plano_cfg["value"] * meses - desconto, 2)
    cycle = "QUARTERLY" if periodicidade == "trimestral" else "MONTHLY"
    now = datetime.utcnow()
    if tenant.plano == "trial" and tenant.trial_expires_at and tenant.trial_expires_at > now:
        next_due = tenant.trial_expires_at.strftime("%Y-%m-%d")
    else:
        next_due = (now + timedelta(days=1)).strftime("%Y-%m-%d")

    headers = {"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/1.0.0"}

    if tenant.subscription_status == "past_due" and tenant.asaas_subscription_id:
        if body.plano != tenant.subscription_plan:
            raise HTTPException(409, "Para regularizar a cobranca, selecione o plano atual da conta.")
        try:
            payments_resp = httpx.get(
                f"{ASAAS_BASE}/payments",
                params={"subscription": tenant.asaas_subscription_id, "limit": 100},
                headers=headers,
                timeout=15,
            )
            if payments_resp.status_code != 200:
                raise HTTPException(502, "Nao foi possivel consultar a cobranca vencida no Asaas.")
            overdue_payments = [
                payment for payment in payments_resp.json().get("data", [])
                if payment.get("status") == "OVERDUE" and payment.get("billingType") == "PIX"
            ]
            if not overdue_payments:
                raise HTTPException(409, "Esta cobranca vencida nao aceita PIX. Escolha cartao de credito.")
            overdue_payments.sort(key=lambda payment: payment.get("dueDate", ""), reverse=True)
            payment_id = overdue_payments[0]["id"]
            due_date = overdue_payments[0].get("dueDate") or next_due
            qr_resp = httpx.get(
                f"{ASAAS_BASE}/payments/{payment_id}/pixQrCode",
                headers=headers,
                timeout=15,
            )
            if qr_resp.status_code != 200:
                raise HTTPException(422, "Nao foi possivel recuperar o QR Code PIX no Asaas.")
            qr_data = qr_resp.json()
        except httpx.TimeoutException:
            raise HTTPException(504, "Timeout ao consultar a cobranca PIX no Asaas.")

        return AssinarPixOut(
            subscriptionId=tenant.asaas_subscription_id,
            plano=tenant.subscription_plan or body.plano,
            periodicidade=periodicidade,
            status="PENDING",
            nextDueDate=due_date,
            value=float(overdue_payments[0].get("value") or valor_total),
            valorMensal=plano_cfg["value"],
            desconto=desconto,
            pixQrCode=qr_data.get("encodedImage", ""),
            pixKey=qr_data.get("payload", ""),
            pixExpiresAt=qr_data.get("expirationDate") or (now + timedelta(hours=24)).isoformat(),
        )

    # 1. Criar assinatura PIX
    try:
        resp = httpx.post(
            f"{ASAAS_BASE}/subscriptions",
            json={
                "customer":    body.asaasCustomerId,
                "billingType": "PIX",
                "nextDueDate": next_due,
                "value":       valor_total,
                "cycle":       cycle,
                "description": plano_cfg["description"],
            },
            headers=headers,
            timeout=20,
        )
        if resp.status_code not in (200, 201):
            raise HTTPException(422, "Asaas nao conseguiu criar a assinatura PIX.")
        sub = resp.json()
        subscription_id = sub.get("id")
        if not subscription_id:
            raise HTTPException(502, "Asaas criou uma resposta sem identificador de assinatura.")
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao conectar com Asaas")

    tenant.asaas_subscription_id = subscription_id
    tenant.subscription_plan = body.plano
    tenant.subscription_cycle = cycle
    tenant.subscription_status = "pending"
    tenant.next_due_date = next_due
    tenant.ativo = True
    tenant.updated_at = datetime.utcnow()
    db.commit()

    # 2. Buscar o pagamento gerado para a assinatura
    try:
        resp = httpx.get(
            f"{ASAAS_BASE}/payments",
            params={"subscription": subscription_id, "limit": 1},
            headers=headers,
            timeout=15,
        )
        if resp.status_code != 200:
            raise HTTPException(502, "Nao foi possivel consultar a primeira cobranca PIX no Asaas.")
        payments = resp.json().get("data", [])
        if not payments:
            raise HTTPException(422, "Nenhum pagamento gerado para a assinatura PIX")
        payment_id = payments[0]["id"]
        due_date = payments[0].get("dueDate", next_due)
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao buscar pagamento")

    # 3. Buscar QR Code PIX do pagamento
    try:
        resp = httpx.get(
            f"{ASAAS_BASE}/payments/{payment_id}/pixQrCode",
            headers=headers,
            timeout=15,
        )
        if resp.status_code != 200:
            raise HTTPException(422, "Nao foi possivel obter o QR Code PIX no Asaas.")
        qr_data = resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao obter QR Code PIX")

    tenant.next_due_date = due_date
    tenant.updated_at = datetime.utcnow()
    db.commit()

    expires_at = (now + timedelta(hours=24)).isoformat()

    return AssinarPixOut(
        subscriptionId=subscription_id,
        plano=body.plano,
        periodicidade=periodicidade,
        status="PENDING",
        nextDueDate=due_date,
        value=valor_total,
        valorMensal=plano_cfg["value"],
        desconto=desconto,
        pixQrCode=qr_data.get("encodedImage", ""),
        pixKey=qr_data.get("payload", ""),
        pixExpiresAt=qr_data.get("expirationDate") or expires_at,
    )


@router.post("/k1/lex/auth/criar-cliente-asaas")
def criar_cliente_asaas(body: HolderInfoIn, db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    """Cria ou recupera um customer no Asaas para o usuario autenticado."""
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")
    customer_data = {
        "name": body.name,
        "email": body.email,
        "cpfCnpj": digits(body.cpfCnpj),
        "phone": digits(body.phone),
        "mobilePhone": digits(body.mobilePhone),
        "postalCode": digits(body.postalCode),
        "addressNumber": body.addressNumber,
        "complement": body.addressComplement,
        "address": body.address,
        "province": body.neighborhood,
        "city": body.city,
    }
    customer_data = {key: value for key, value in customer_data.items() if value not in (None, "")}
    try:
        if tenant.asaas_customer_id:
            resp = httpx.put(
                f"{ASAAS_BASE}/customers/{tenant.asaas_customer_id}",
                json=customer_data,
                headers={"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json"},
                timeout=15,
            )
        else:
            resp = httpx.post(
                f"{ASAAS_BASE}/customers",
                json=customer_data,
                headers={"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json"},
                timeout=15,
            )
        if resp.status_code not in (200, 201):
            raise HTTPException(422, "Asaas recusou os dados do titular. Confira e tente novamente.")
        customer_id = tenant.asaas_customer_id or resp.json().get("id")
        tenant.asaas_customer_id = customer_id
        tenant.billing_name = body.name
        tenant.billing_email = body.email
        tenant.billing_cpf_cnpj = digits(body.cpfCnpj)
        tenant.billing_phone = digits(body.phone)
        tenant.billing_mobile_phone = digits(body.mobilePhone)
        tenant.billing_postal_code = digits(body.postalCode)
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


@router.get("/k1/lex/auth/billing-profile")
def billing_profile(db: Session = Depends(get_db), payload=Depends(verify_token)):
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")

    cpf_cnpj = tenant.billing_cpf_cnpj
    phone = tenant.billing_phone
    mobile_phone = tenant.billing_mobile_phone
    if tenant.asaas_customer_id and (not cpf_cnpj or (not phone and not mobile_phone)):
        try:
            response = httpx.get(
                f"{ASAAS_BASE}/customers/{tenant.asaas_customer_id}",
                headers={"access_token": KEALEX_ASAAS_API_KEY},
                timeout=10,
            )
            if response.status_code == 200:
                customer = response.json()
                cpf_cnpj = cpf_cnpj or customer.get("cpfCnpj")
                phone = phone or customer.get("phone")
                mobile_phone = mobile_phone or customer.get("mobilePhone")
                tenant.billing_cpf_cnpj = cpf_cnpj
                tenant.billing_phone = phone
                tenant.billing_mobile_phone = mobile_phone
                db.commit()
        except httpx.TimeoutException:
            pass

    return {
        "name": tenant.billing_name or "",
        "email": tenant.billing_email or "",
        "cpfCnpj": cpf_cnpj or "",
        "phone": phone or "",
        "mobilePhone": mobile_phone or "",
        "postalCode": tenant.billing_postal_code or "",
        "address": tenant.billing_address or "",
        "addressNumber": tenant.billing_address_number or "",
        "addressComplement": tenant.billing_complement or "",
        "neighborhood": tenant.billing_neighborhood or "",
        "city": tenant.billing_city or "",
        "state": tenant.billing_state or "",
    }


@router.post("/k1/lex/auth/asaas-webhook")
async def asaas_webhook(
    request: Request,
    db: Session = Depends(get_db),
    access_token: str | None = Header(default=None, alias="asaas-access-token"),
):
    expected = os.getenv("KEALEX_ASAAS_WEBHOOK_TOKEN", "")
    if not expected or not access_token or not hmac.compare_digest(access_token, expected):
        raise HTTPException(401, "Webhook nao autenticado")

    event = await request.json()
    event_id = event.get("id")
    event_name = event.get("event", "")
    if not event_id:
        raise HTTPException(400, "Evento sem identificador")
    if db.get(AsaasWebhookEvent, event_id):
        return {"ok": True, "duplicate": True}

    # Registra todo evento vÃ¡lido, mesmo quando nÃ£o estiver associado a uma
    # assinatura (por exemplo, eventos de pagamentos avulsos).
    db.add(AsaasWebhookEvent(id=event_id, event=event_name))

    payment = event.get("payment") or {}
    subscription_event = event.get("subscription") or {}
    checkout_event = event.get("checkout") or {}
    if event_name in ("CHECKOUT_CANCELED", "CHECKOUT_EXPIRED"):
        tenant_ref = checkout_event.get("externalReference")
        checkout_tenant = db.query(Tenant).filter_by(id=tenant_ref).with_for_update().first() if tenant_ref else None
        if not checkout_tenant and checkout_event.get("id"):
            checkout_tenant = db.query(Tenant).filter_by(asaas_checkout_id=checkout_event.get("id")).with_for_update().first()
        if checkout_tenant and checkout_tenant.asaas_checkout_id == checkout_event.get("id"):
            checkout_tenant.asaas_checkout_id = None
            checkout_tenant.updated_at = datetime.utcnow()

    tenant_ref = subscription_event.get("externalReference") or payment.get("externalReference")
    if event_name == "SUBSCRIPTION_CREATED" and tenant_ref:
        checkout_tenant = db.query(Tenant).filter_by(id=tenant_ref).with_for_update().first()
        if (checkout_tenant and checkout_tenant.asaas_checkout_id
                and subscription_event.get("customer") == checkout_tenant.asaas_customer_id):
            checkout_tenant.asaas_subscription_id = subscription_event.get("id")
            checkout_tenant.asaas_checkout_id = None
            checkout_tenant.subscription_status = "pending"
            checkout_tenant.subscription_cycle = subscription_event.get("cycle") or checkout_tenant.subscription_cycle
            checkout_tenant.next_due_date = subscription_event.get("nextDueDate") or checkout_tenant.next_due_date
            checkout_tenant.updated_at = datetime.utcnow()

    subscription_id = payment.get("subscription") or subscription_event.get("id")
    if not subscription_id:
        db.commit()
        return {"ok": True, "ignored": True}
    tenant = db.query(Tenant).filter_by(asaas_subscription_id=subscription_id).with_for_update().first()
    if not tenant and tenant_ref:
        candidate = db.query(Tenant).filter_by(id=tenant_ref).with_for_update().first()
        customer_id = payment.get("customer") or subscription_event.get("customer")
        if (candidate and candidate.asaas_checkout_id
                and customer_id == candidate.asaas_customer_id):
            candidate.asaas_subscription_id = subscription_id
            candidate.asaas_checkout_id = None
            candidate.subscription_status = "pending"
            candidate.updated_at = datetime.utcnow()
            tenant = candidate
    if tenant:
        if event_name in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
            grant_subscription_period(tenant, payment.get("id"))
            tenant.next_due_date = payment.get("dueDate") or tenant.next_due_date
            db.query(Usuario).filter_by(tenant_id=tenant.id).update({"ativo": True})
        elif event_name == "PAYMENT_OVERDUE":
            tenant.subscription_status = "past_due"
            tenant.ativo = False
        elif event_name == "SUBSCRIPTION_DELETED":
            tenant.subscription_status = "canceled"
            tenant.ativo = False
        tenant.updated_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "ignored": tenant is None}

@router.get("/k1/lex/auth/billing-status")
def billing_status(db: Session = Depends(get_db), payload=Depends(verify_checkout_token)):
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant:
        raise HTTPException(404, "Tenant nao encontrado")
    now = datetime.utcnow()
    if tenant.plano == "trial":
        trial_expired = not tenant.trial_expires_at or tenant.trial_expires_at <= now
        if tenant.subscription_status == "pending" and trial_expired:
            status = "pending"
        else:
            status = "trial_expired" if trial_expired else "trial"
    elif tenant.plano in ("starter", "professional", "enterprise"):
        subscription_status = (tenant.subscription_status or "").lower()
        if subscription_status in ("pending", "past_due", "canceled"):
            status = subscription_status
        elif (tenant.subscription_expires_at and now >= tenant.subscription_expires_at):
            status = "past_due"
        elif tenant.ativo and subscription_status == "active":
            status = "active"
        else:
            status = "inactive"
    else:
        status = "inactive"
    return {
        "plano": tenant.subscription_plan if tenant.asaas_checkout_id else tenant.plano,
        "status": status,
        "subscriptionStatus": tenant.subscription_status,
        "nextDueDate": tenant.next_due_date,
        "trialExpiresAt": tenant.trial_expires_at.isoformat() if tenant.trial_expires_at else None,
        "subscriptionExpiresAt": tenant.subscription_expires_at.isoformat() + "Z" if tenant.subscription_expires_at else None,
        "periodicidade": "trimestral" if tenant.subscription_cycle == "QUARTERLY" else "mensal",
        "checkoutUrl": f"https://asaas.com/checkoutSession/show?id={quote(str(tenant.asaas_checkout_id))}" if tenant.asaas_checkout_id else None,
    }


@router.post("/k1/lex/auth/assinatura/reativar", response_model=AssinarOut)
def reativar_assinatura(body: dict = {}, db: Session = Depends(get_db), payload=Depends(verify_token)):
    """Verifica o status do pagamento pendente no Asaas e atualiza o tenant."""
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant or not tenant.asaas_subscription_id:
        raise HTTPException(404, "Nenhuma assinatura encontrada")
    if tenant.subscription_status == "active":
        raise HTTPException(409, "Assinatura ja esta ativa")

    headers = {"access_token": KEALEX_ASAAS_API_KEY, "Content-Type": "application/json", "User-Agent": "Kealex/1.0.0"}
    try:
        resp = httpx.get(
            f"{ASAAS_BASE}/payments",
            params={"subscription": tenant.asaas_subscription_id, "limit": 1},
            headers=headers,
            timeout=15,
        )
        payments = resp.json().get("data", []) if resp.status_code == 200 else []
        if not payments:
            raise HTTPException(422, "Nenhum pagamento encontrado para reativar")
        payment = payments[0]
        payment_status = (payment.get("status") or "").upper()
        plano_cfg = PLANOS.get(tenant.subscription_plan or tenant.plano, {})
        now = datetime.utcnow()
        if payment_status in ("CONFIRMED", "RECEIVED"):
            grant_subscription_period(tenant, payment.get("id"))
            db.query(Usuario).filter_by(tenant_id=tenant.id).update({"ativo": True})
            db.commit()
        return AssinarOut(
            subscriptionId=tenant.asaas_subscription_id,
            plano=tenant.subscription_plan or tenant.plano,
            periodicidade="mensal",
            status=payment_status or "PENDING",
            nextDueDate=payment.get("dueDate") or now.strftime("%Y-%m-%d"),
            value=payment.get("value") or plano_cfg.get("value", 0),
            valorMensal=plano_cfg.get("value", 0),
            desconto=0.0,
        )
    except httpx.TimeoutException:
        raise HTTPException(504, "Timeout ao conectar com Asaas")


@router.get("/k1/lex/auth/assinatura")
def get_assinatura(db: Session = Depends(get_db), payload=Depends(verify_token)):
    tenant = db.query(Tenant).filter_by(id=payload.get("tenant_id")).first()
    if not tenant or not tenant.asaas_subscription_id:
        raise HTTPException(404, "Nenhuma assinatura encontrada")

    periodicidade = "mensal"
    pix_qr_code = None
    pix_key = None
    pix_expires_at = None
    billing_type = None

    # Tenta buscar detalhes atualizados no Asaas
    try:
        headers = {"access_token": KEALEX_ASAAS_API_KEY, "User-Agent": "Kealex/1.0.0"}
        resp = httpx.get(
            f"{ASAAS_BASE}/subscriptions/{tenant.asaas_subscription_id}",
            headers=headers,
            timeout=10,
        )
        if resp.status_code == 200:
            sub = resp.json()
            cycle = (sub.get("cycle") or "").upper()
            periodicidade = "trimestral" if cycle == "QUARTERLY" else "mensal"

        # Se pendente, tenta buscar QR Code do pagamento mais recente
        if tenant.subscription_status in ("pending", "past_due"):
            pay_resp = httpx.get(
                f"{ASAAS_BASE}/payments",
                params={"subscription": tenant.asaas_subscription_id, "limit": 100},
                headers=headers,
                timeout=10,
            )
            if pay_resp.status_code == 200:
                payments = [
                    payment for payment in pay_resp.json().get("data", [])
                    if payment.get("status") in ("PENDING", "OVERDUE")
                ]
                if payments:
                    payments.sort(key=lambda payment: payment.get("dueDate", ""), reverse=True)
                    payment = payments[0]
                    billing_type = (payment.get("billingType") or "").upper()
                    if billing_type == "PIX":
                        qr_resp = httpx.get(
                            f"{ASAAS_BASE}/payments/{payment['id']}/pixQrCode",
                            headers=headers,
                            timeout=10,
                        )
                        if qr_resp.status_code == 200:
                            qr = qr_resp.json()
                            pix_qr_code = qr.get("encodedImage")
                            pix_key = qr.get("payload")
                            pix_expires_at = qr.get("expirationDate")
    except httpx.TimeoutException:
        pass

    plano_cfg = PLANOS.get(tenant.subscription_plan or tenant.plano, {})
    return {
        "subscriptionId": tenant.asaas_subscription_id,
        "plano": tenant.subscription_plan or tenant.plano,
        "periodicidade": periodicidade,
        "valor": plano_cfg.get("value", 0),
        "status": tenant.subscription_status or "inactive",
        "subscriptionStatus": tenant.subscription_status or "pending",
        "billingType": billing_type,
        "createdAt": tenant.created_at.isoformat() if tenant.created_at else None,
        "nextDueDate": tenant.next_due_date,
        "pixQrCode": pix_qr_code,
        "pixKey": pix_key,
        "pixExpiresAt": pix_expires_at,
    }

