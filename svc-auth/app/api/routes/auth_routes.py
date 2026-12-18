import hashlib
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.application.session.service import (
    ACTIVITY_MIN_INTERVAL_SECONDS,
    AuditEvent,
    create_session,
    expire_if_idle,
    is_within_reuse_grace,
    lookup_refresh_token,
    record_audit,
    revoke_session,
    rotate_refresh_token,
)
from app.application.session.policy import idle_timeout
from app.core import clock
from app.core.config import KEALEX_SECRET_KEY, ALGORITHM, TRIAL_DAYS
from app.core.session_settings import SessionSettings, load_session_settings
from app.infrastructure.database.models.auth_models import Usuario, Tenant, Escritorio, RoleEnum
from app.infrastructure.database.models.session_models import UserSession
from app.infrastructure.database.session import get_db
from app.infrastructure.security.bcrypt_hasher import hash_password, verify_password
from app.infrastructure.security.jwt_provider import create_access_token, decode_legacy_refresh_token, verify_token
from app.infrastructure.security.rate_limit import SlidingWindowLimiter
from app.infrastructure.security.request_guards import require_trusted_origin, require_web_client
from app.api.dependencies import require_active_trial
from app.api.schemas.auth_schema import LoginIn, RegisterIn, PreRegisterIn, PreRegisterOut
from app.api.schemas.user_schema import AuthUser
from app.core.normalization import digits

router = APIRouter()
REFRESH_COOKIE_NAME = "kealex_refresh_token"
REFRESH_COOKIE_PATH = "/k1/lex/auth"

_startup_settings = load_session_settings()
_login_ip_limiter = SlidingWindowLimiter(limit=_startup_settings.login_rate_limit_per_min, window_seconds=60)
_login_user_limiter = SlidingWindowLimiter(limit=_startup_settings.login_rate_limit_per_min, window_seconds=60)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


def _set_session_cookie(response: Response, raw_token: str, remember_me: bool, settings: SessionSettings) -> None:
    # Sem Max-Age: cookie de sessão. Com "Lembrar-me": 30 dias.
    extra = {"max_age": settings.remember_me_days * 24 * 60 * 60} if remember_me else {}
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=True,
        samesite="none",
        path=REFRESH_COOKIE_PATH,
        **extra,
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=True,
        httponly=True,
        samesite="none",
    )


def _unauthorized(detail: str) -> JSONResponse:
    response = JSONResponse(status_code=401, content={"detail": detail})
    _clear_session_cookie(response)
    return response


def _enforce_login_rate_limit(request: Request, email: str) -> None:
    now_seconds = clock.utcnow().timestamp()
    ip_key = f"ip:{_client_ip(request) or 'unknown'}"
    # A chave por usuário não guarda o e-mail em claro.
    user_key = "user:" + hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
    ip_allowed = _login_ip_limiter.allow(ip_key, now_seconds)
    user_allowed = _login_user_limiter.allow(user_key, now_seconds)
    if not (ip_allowed and user_allowed):
        raise HTTPException(429, "Muitas tentativas de login. Aguarde um minuto.")


def _start_session(db: Session, user: Usuario, request: Request, *, remember_me: bool, now: datetime, event: AuditEvent):
    session, raw_token = create_session(
        db,
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        remember_me_requested=remember_me,
        ip=_client_ip(request),
        user_agent=_user_agent(request),
        settings=load_session_settings(),
        now=now,
    )
    record_audit(
        db,
        event=event,
        user_id=user.id,
        tenant_id=user.tenant_id,
        session_id=session.id,
        ip=_client_ip(request),
        user_agent=_user_agent(request),
        now=now,
    )
    return session, raw_token


def _auth_user_response(db: Session, user: Usuario, tenant: Tenant | None, access_token: str) -> AuthUser:
    office_name = (
        db.query(Escritorio.nome).filter_by(id=user.escritorio_id, tenant_id=user.tenant_id).scalar()
        if user.escritorio_id else None
    )
    return AuthUser(
        id=user.id,
        nome=user.nome,
        email=user.email,
        role=user.role,
        tenantId=user.tenant_id,
        accessToken=access_token,
        plano=tenant.plano if tenant else "trial",
        subscriptionStatus=tenant.subscription_status if tenant else None,
        tenantAtivo=tenant.ativo if tenant else False,
        trialStartedAt=tenant.trial_started_at.isoformat() if tenant and tenant.trial_started_at else None,
        trialExpiresAt=tenant.trial_expires_at.isoformat() if tenant and tenant.trial_expires_at else None,
        subscriptionExpiresAt=tenant.subscription_expires_at.isoformat() + "Z" if tenant and tenant.subscription_expires_at else None,
        escritorioId=getattr(user, 'escritorio_id', None),
        codigoEscritorio=getattr(user, 'codigo', None),
        escritorioNome=office_name,
        modalidade="escritorio" if user.escritorio_id else "autonomo",
    )

@router.post("/k1/lex/auth/register", response_model=AuthUser, status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    require_trusted_origin(request)
    cpf_cnpj = digits(body.cpfCnpj)
    if not cpf_cnpj or len(cpf_cnpj) not in (11, 14):
        raise HTTPException(400, "Informe um CPF ou CNPJ válido.")

    # e-mail já cadastrado?
    if db.query(Usuario).filter_by(email=body.email).first():
        raise HTTPException(409, "E-mail já cadastrado. Acesse /entrar para fazer login.")

    role_by_profile = {
        "advogado": RoleEnum.advogado,
        "escritorio": RoleEnum.escritorio,
        "juridico": RoleEnum.juridico,
        "corporativo": RoleEnum.juridico,
    }
    selected_role = role_by_profile.get(body.perfil)
    if selected_role is None:
        raise HTTPException(400, "Selecione um perfil válido para o cadastro.")
    now   = datetime.utcnow()
    slug  = body.email.split("@")[0].lower().replace(".", "-")[:80]

    # garante slug único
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
        billing_cpf_cnpj=cpf_cnpj,
        billing_mobile_phone=digits(body.whatsapp),
    )
    db.add(tenant)
    db.flush()  # gera tenant.id sem commit

    office = None
    if selected_role == RoleEnum.escritorio:
        office = Escritorio(
            tenant_id=tenant.id,
            nome=body.nome,
            cnpj=cpf_cnpj if len(cpf_cnpj) == 14 else None,
            telefone=digits(body.whatsapp),
            email=body.email,
            limite_advogados=3,
            codigo="KX-" + uuid.uuid4().hex[:12].upper(),
        )
        db.add(office)
        db.flush()
    senha_final = body.senha if body.senha and len(body.senha) >= 6 else str(uuid.uuid4())[:8]
    user = Usuario(
        tenant_id=tenant.id,
        nome=body.nome,
        email=body.email,
        senha_hash=hash_password(senha_final),
        role=selected_role,
        escritorio_id=office.id if office else None,
        codigo=office.codigo if office else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.refresh(tenant)

    print("[REGISTER] Trial tenant created")

    now = clock.utcnow()
    session, raw_token = _start_session(db, user, request, remember_me=False, now=now, event=AuditEvent.login)
    db.commit()
    _set_session_cookie(response, raw_token, False, load_session_settings())
    return AuthUser(
        id=user.id,
        nome=user.nome,
        email=user.email,
        role=user.role,
        tenantId=tenant.id,
        accessToken=create_access_token(user, session.id, now),
        plano=tenant.plano,
        subscriptionStatus=tenant.subscription_status,
        tenantAtivo=tenant.ativo,
        trialStartedAt=tenant.trial_started_at.isoformat(),
        trialExpiresAt=tenant.trial_expires_at.isoformat(),
        subscriptionExpiresAt=tenant.subscription_expires_at.isoformat() + "Z" if tenant.subscription_expires_at else None,
        escritorioId=getattr(user, 'escritorio_id', None),
        codigoEscritorio=getattr(user, 'codigo', None),
        escritorioNome=office.nome if office else None,
        modalidade="escritorio" if user.escritorio_id else "autonomo",
    )


# ── Sessão: login, refresh, logout e atividade ──────────────────────────────

@router.post("/k1/lex/auth/login", response_model=AuthUser)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    require_trusted_origin(request)
    _enforce_login_rate_limit(request, body.email)
    now = clock.utcnow()
    user = db.query(Usuario).filter_by(email=body.email, ativo=True).first()
    if not user or not verify_password(body.senha, user.senha_hash):
        record_audit(
            db,
            event=AuditEvent.login_failed,
            user_id=user.id if user else None,
            tenant_id=user.tenant_id if user else None,
            session_id=None,
            ip=_client_ip(request),
            user_agent=_user_agent(request),
            now=now,
        )
        db.commit()
        raise HTTPException(401, "Credenciais inválidas")

    # Contas com trial vencido ainda podem autenticar para acessar a area de cobranca.
    tenant = db.query(Tenant).filter_by(id=user.tenant_id).first()
    session, raw_token = _start_session(db, user, request, remember_me=body.rememberMe, now=now, event=AuditEvent.login)
    db.commit()
    _set_session_cookie(response, raw_token, session.remember_me, load_session_settings())
    return _auth_user_response(db, user, tenant, create_access_token(user, session.id, now))


@router.post("/k1/lex/auth/refresh", response_model=AuthUser)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    require_trusted_origin(request)
    require_web_client(request)
    if not refresh_token:
        raise HTTPException(401, "Sessao ausente ou expirada")

    now = clock.utcnow()
    settings = load_session_settings()
    session, is_reuse = lookup_refresh_token(db, refresh_token)
    if session is None:
        return _refresh_legacy(refresh_token, request, response, db, now, settings)

    if is_reuse:
        # Corrida entre abas: o token acabou de ser rotacionado. Não revoga nada.
        if session.revoked_at is None and is_within_reuse_grace(session, now):
            raise HTTPException(401, "Renovação simultânea; tente novamente")
        # Token antigo usado de novo fora da janela: reuso. Revoga a sessão inteira.
        revoke_session(db, session, reason="token_reuse", now=now)
        record_audit(
            db,
            event=AuditEvent.token_reuse,
            user_id=session.user_id,
            tenant_id=session.tenant_id,
            session_id=session.id,
            ip=_client_ip(request),
            user_agent=_user_agent(request),
            now=now,
        )
        db.commit()
        return _unauthorized("Sessão encerrada por segurança")

    if session.revoked_at is not None:
        return _unauthorized("Sessão encerrada")

    user = db.query(Usuario).filter_by(id=session.user_id, tenant_id=session.tenant_id, ativo=True).first()
    if user is None:
        revoke_session(db, session, reason="user_inactive", now=now)
        db.commit()
        return _unauthorized("Sessão inválida")

    # Refresh não renova a ociosidade: só o endpoint de atividade faz isso.
    if expire_if_idle(db, session, role=user.role, settings=settings, now=now):
        db.commit()
        return _unauthorized("Sessão expirada por inatividade")

    raw_token = rotate_refresh_token(session, now)
    record_audit(
        db,
        event=AuditEvent.refresh,
        user_id=session.user_id,
        tenant_id=session.tenant_id,
        session_id=session.id,
        ip=_client_ip(request),
        user_agent=_user_agent(request),
        now=now,
    )
    tenant = db.query(Tenant).filter_by(id=user.tenant_id).first()
    db.commit()
    _set_session_cookie(response, raw_token, session.remember_me, settings)
    return _auth_user_response(db, user, tenant, create_access_token(user, session.id, now))


def _refresh_legacy(refresh_token: str, request: Request, response: Response, db: Session, now: datetime, settings: SessionSettings):
    """Converte, uma única vez, o refresh JWT antigo em sessão nova. Desligável por SESSION_LEGACY_REFRESH_ENABLED."""
    if not settings.legacy_refresh_enabled:
        return _unauthorized("Sessao invalida ou expirada")
    try:
        payload = decode_legacy_refresh_token(refresh_token)
    except HTTPException:
        return _unauthorized("Sessao invalida ou expirada")
    user = db.query(Usuario).filter_by(id=payload["sub"], tenant_id=payload["tenant_id"], ativo=True).first()
    if user is None:
        return _unauthorized("Sessão inválida")
    session, raw_token = _start_session(db, user, request, remember_me=False, now=now, event=AuditEvent.refresh)
    tenant = db.query(Tenant).filter_by(id=user.tenant_id).first()
    db.commit()
    _set_session_cookie(response, raw_token, False, settings)
    return _auth_user_response(db, user, tenant, create_access_token(user, session.id, now))


@router.post("/k1/lex/auth/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    require_trusted_origin(request)
    require_web_client(request)
    now = clock.utcnow()
    if refresh_token:
        session, _ = lookup_refresh_token(db, refresh_token)
        if session is not None and session.revoked_at is None:
            revoke_session(db, session, reason="logout", now=now)
            record_audit(
                db,
                event=AuditEvent.logout,
                user_id=session.user_id,
                tenant_id=session.tenant_id,
                session_id=session.id,
                ip=_client_ip(request),
                user_agent=_user_agent(request),
                now=now,
            )
            db.commit()
    _clear_session_cookie(response)


@router.post("/k1/lex/auth/activity")
def activity(request: Request, db: Session = Depends(get_db), payload=Depends(verify_token)):
    """Sinal de atividade do usuário. Requisições automáticas enviam X-Background-Request: true e não contam."""
    require_trusted_origin(request)
    require_web_client(request)
    now = clock.utcnow()
    settings = load_session_settings()
    role = payload.get("role")
    session = db.query(UserSession).filter_by(
        id=payload.get("session_id"), user_id=payload.get("sub"), tenant_id=payload.get("tenant_id"),
    ).first()
    if session is None or session.revoked_at is not None:
        raise HTTPException(401, "Sessão encerrada")
    if expire_if_idle(db, session, role=role, settings=settings, now=now):
        db.commit()
        raise HTTPException(401, "Sessão expirada por inatividade")

    if request.headers.get("X-Background-Request", "").strip().lower() != "true":
        elapsed = (now - session.last_activity_at).total_seconds()
        if elapsed < ACTIVITY_MIN_INTERVAL_SECONDS:
            raise HTTPException(429, "Atividade já registrada recentemente")
        session.last_activity_at = now
        db.commit()

    timeout = idle_timeout(role, session.remember_me, settings)
    remaining = max(timedelta(0), timeout - (now - session.last_activity_at))
    return {
        "idleTimeoutSeconds": int(timeout.total_seconds()),
        "idleRemainingSeconds": int(remaining.total_seconds()),
        "warningBeforeSeconds": settings.warning_before_min * 60,
    }


@router.post("/k1/lex/auth/pre-register", response_model=PreRegisterOut, status_code=201)
def pre_register(body: PreRegisterIn, db: Session = Depends(get_db)):
    """Cria usuario INATIVO + tenant pendente. Ativado apos pagamento confirmado."""
    if len(body.senha) < 6:
        raise HTTPException(400, "Senha deve ter no minimo 6 caracteres")
    if db.query(Usuario).filter_by(email=body.email).first():
        raise HTTPException(409, "E-mail ja cadastrado. Acesse /entrar para fazer login.")

    slug = body.email.split("@")[0].lower().replace(".", "-")[:80]
    base_slug, counter = slug, 1
    while db.query(Tenant).filter_by(slug=slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    now = datetime.utcnow()
    tenant = Tenant(
        nome=body.nome, slug=slug,
        plano="trial",
        trial_started_at=now,
        trial_expires_at=now + timedelta(days=TRIAL_DAYS),
        ativo=True,
    )
    db.add(tenant)
    db.flush()

    user = Usuario(
        tenant_id=tenant.id, nome=body.nome, email=body.email,
        senha_hash=hash_password(body.senha), role=RoleEnum.advogado,
        ativo=True,  # teste gratis liberado; billing valida o entitlement
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # token temporario para o fluxo de assinatura (nao passa pelo trial guard)
    token = jwt.encode(
        {"sub": user.id, "role": user.role, "tenant_id": tenant.id,
         "exp": datetime.utcnow() + timedelta(hours=2), "pre": True},
        KEALEX_SECRET_KEY, ALGORITHM,
    )
    print("[PRE-REGISTER] Inactive user created")
    return PreRegisterOut(userId=user.id, tenantId=tenant.id, token=token)


@router.post("/k1/lex/auth/ativar", response_model=AuthUser)
def ativar_usuario(db: Session = Depends(get_db), payload=Depends(verify_token)):
    """Endpoint legado desativado: somente webhook autenticado altera entitlement."""
    raise HTTPException(410, "Ativacao manual desativada. Aguarde a confirmacao do pagamento.")


# ── Assinatura (Asaas) ────────────────────────────────────────────────────────

