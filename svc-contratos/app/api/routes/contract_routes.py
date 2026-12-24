import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import require_permission
from app.api.schemas.contracts import ContractCreate
from app.infrastructure.database.models import Contract, ContractFinancialTerms, ContractOutboxEvent, ContractSigner, SignatureEvent
from app.infrastructure.database.session import get_db

router = APIRouter(prefix="/v1/lex/contratos", tags=["contratos"])


def _serialize(contract: Contract, signers: list[ContractSigner]):
    return {"id": contract.id, "title": contract.title, "kind": contract.kind, "status": contract.status, "client_id": contract.client_id,
            "client_name": contract.client_id, "version": contract.version, "created_at": contract.created_at.isoformat(),
            "expires_at": contract.expires_at.isoformat() if contract.expires_at else None,
            "signers": [{"name": signer.name, "role": signer.role, "status": signer.status} for signer in signers]}


def _get_contract(db: Session, contract_id: str, tenant_id: str):
    contract = db.query(Contract).filter_by(id=contract_id, tenant_id=tenant_id).first()
    if not contract:
        raise HTTPException(404, "Contrato não encontrado")
    return contract


@router.get("")
def list_contracts(db: Session = Depends(get_db), payload=Depends(require_permission("contratos:read"))):
    contracts = db.query(Contract).filter_by(tenant_id=payload["tenant_id"]).order_by(Contract.created_at.desc()).limit(500).all()
    return [_serialize(item, db.query(ContractSigner).filter_by(tenant_id=payload["tenant_id"], contract_id=item.id).all()) for item in contracts]


@router.get("/{contract_id}")
def get_contract(contract_id: str, db: Session = Depends(get_db), payload=Depends(require_permission("contratos:read"))):
    tenant_id = payload["tenant_id"]
    contract = _get_contract(db, contract_id, tenant_id)
    signers = db.query(ContractSigner).filter_by(tenant_id=tenant_id, contract_id=contract.id).order_by(ContractSigner.order_index.asc()).all()
    detalhe = _serialize(contract, signers)
    detalhe["content"] = contract.content
    detalhe["original_sha256"] = contract.original_sha256
    detalhe["final_sha256"] = contract.final_sha256
    detalhe["signers"] = [{"name": signer.name, "email": signer.email, "role": signer.role, "status": signer.status, "order_index": signer.order_index, "signed_at": signer.signed_at.isoformat() if signer.signed_at else None} for signer in signers]
    return detalhe


@router.post("", status_code=201)
def create_contract(body: ContractCreate, request: Request, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), db: Session = Depends(get_db), payload=Depends(require_permission("contratos:write"))):
    tenant_id = payload["tenant_id"]
    client_conditions = ["id = :client_id", "tenant_id = :tenant_id"]
    client_params = {"client_id": body.client_id, "tenant_id": tenant_id}
    if payload.get("role") == "advogado":
        client_conditions.append("advogado_id = :user_id")
        client_params["user_id"] = payload["sub"]
    client = db.execute(text("SELECT id FROM clientes WHERE " + " AND ".join(client_conditions)), client_params).first()
    if not client:
        raise HTTPException(404, "Cliente não encontrado no escopo autorizado")
    if body.process_id:
        process_conditions = ["id = :process_id", "tenant_id = :tenant_id", "cliente_id = :client_id"]
        process_params = {"process_id": body.process_id, "tenant_id": tenant_id, "client_id": body.client_id}
        if payload.get("role") == "advogado":
            process_conditions.extend(["advogado_id = :user_id", "user_id = :user_id"])
            process_params["user_id"] = payload["sub"]
        if not db.execute(text("SELECT id FROM processos WHERE " + " AND ".join(process_conditions)), process_params).first():
            raise HTTPException(404, "Processo não encontrado no escopo autorizado")
    if body.template_id:
        # Templates are tenant-owned; never accept cross-tenant references.
        from app.infrastructure.database.models import ContractTemplate
        if not db.query(ContractTemplate).filter_by(id=body.template_id, tenant_id=tenant_id, active=True).first():
            raise HTTPException(404, "Modelo não encontrado")
    if idempotency_key:
        existing = db.query(ContractOutboxEvent).filter_by(tenant_id=tenant_id, idempotency_key=f"create:{idempotency_key}").first()
        if existing:
            prior = db.query(Contract).filter_by(id=existing.aggregate_id, tenant_id=tenant_id).first()
            if prior:
                return _serialize(prior, db.query(ContractSigner).filter_by(tenant_id=tenant_id, contract_id=prior.id).all())
    now = datetime.now(timezone.utc)
    contract = Contract(tenant_id=tenant_id, created_by=payload["sub"], client_id=body.client_id, process_id=body.process_id,
                        template_id=body.template_id, title=body.title, kind=body.kind, status="rascunho", version=1, content=body.content,
                        original_sha256=hashlib.sha256(body.content.encode("utf-8")).hexdigest(), expires_at=now + timedelta(days=body.expiration_days))
    db.add(contract)
    db.flush()
    for signer_data in body.signers:
        db.add(ContractSigner(tenant_id=tenant_id, contract_id=contract.id, name=signer_data.name, email=signer_data.email, role=signer_data.role, order_index=signer_data.order_index))
    if body.financial_terms and body.kind in {"CONTRATO_HONORARIOS", "ADITIVO"}:
        terms = body.financial_terms
        db.add(ContractFinancialTerms(tenant_id=tenant_id, contract_id=contract.id, fixed_cents=terms.get("fixed_cents"), entry_cents=terms.get("entry_cents"), installments=terms.get("installments"), first_due_date=terms.get("first_due_date"), success_percent=str(terms.get("success_percent")) if terms.get("success_percent") is not None else None, recurrence=terms.get("recurrence"), cost_center_id=terms.get("cost_center_id")))
    db.add(SignatureEvent(tenant_id=tenant_id, contract_id=contract.id, event_type="contract.created", ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent", "")[:500], document_sha256=contract.original_sha256, evidence={"version": 1, "actor_user_id": payload["sub"], "request_id": request.state.request_id, "correlation_id": request.state.correlation_id}))
    outbox_key = f"create:{idempotency_key}" if idempotency_key else f"created:{contract.id}"
    db.add(ContractOutboxEvent(tenant_id=tenant_id, aggregate_id=contract.id, event_type="contract.created", idempotency_key=outbox_key, payload={"contract_id": contract.id, "tenant_id": tenant_id, "actor_user_id": payload["sub"], "request_id": request.state.request_id, "correlation_id": request.state.correlation_id, "client_id": body.client_id, "kind": body.kind, "version": 1}))
    db.commit()
    return _serialize(contract, db.query(ContractSigner).filter_by(tenant_id=tenant_id, contract_id=contract.id).all())


@router.post("/{contract_id}/send")
def send_contract(contract_id: str, request: Request, db: Session = Depends(get_db), payload=Depends(require_permission("contratos:write"))):
    contract = _get_contract(db, contract_id, payload["tenant_id"])
    if contract.status != "rascunho":
        raise HTTPException(409, "Somente rascunhos podem ser enviados")
    signers = db.query(ContractSigner).filter_by(tenant_id=payload["tenant_id"], contract_id=contract.id).all()
    if not signers:
        raise HTTPException(422, "Adicione ao menos um signatário antes do envio")
    contract.status = "aguardando_assinaturas"
    now = datetime.now(timezone.utc)
    db.add(SignatureEvent(tenant_id=payload["tenant_id"], contract_id=contract.id, event_type="contract.sent", ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent", "")[:500], document_sha256=contract.original_sha256, evidence={"signer_count": len(signers)}))
    event_id = str(uuid.uuid4())
    db.add(ContractOutboxEvent(tenant_id=payload["tenant_id"], aggregate_id=contract.id, event_type="contract.sent", idempotency_key=f"sent:{contract.id}:v{contract.version}", payload={"event_id": event_id, "contract_id": contract.id, "tenant_id": payload["tenant_id"], "client_id": contract.client_id, "kind": contract.kind, "version": contract.version, "expires_at": contract.expires_at.isoformat() if contract.expires_at else None, "signers": [{"email": item.email, "role": item.role, "order": item.order_index} for item in signers]}))
    db.commit()
    return _serialize(contract, signers)


@router.post("/{contract_id}/versions")
def create_version(contract_id: str, body: dict, db: Session = Depends(get_db), payload=Depends(require_permission("contratos:write"))):
    contract = _get_contract(db, contract_id, payload["tenant_id"])
    if contract.status != "rascunho":
        raise HTTPException(409, "Documento bloqueado após início das assinaturas")
    content = body.get("content")
    if not isinstance(content, str) or len(content) < 10:
        raise HTTPException(422, "Conteúdo inválido")
    contract.version += 1
    contract.content = content
    contract.original_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    db.add(SignatureEvent(tenant_id=payload["tenant_id"], contract_id=contract.id, event_type="contract.versioned", document_sha256=contract.original_sha256, evidence={"version": contract.version}))
    db.commit()
    return {"id": contract.id, "version": contract.version, "original_sha256": contract.original_sha256}


@router.get("/{contract_id}/audit")
def audit_trail(contract_id: str, db: Session = Depends(get_db), payload=Depends(require_permission("contratos:read"))):
    _get_contract(db, contract_id, payload["tenant_id"])
    return [{"event_type": event.event_type, "occurred_at": event.occurred_at.isoformat(), "ip_address": event.ip_address, "user_agent": event.user_agent, "document_sha256": event.document_sha256, "evidence": event.evidence} for event in db.query(SignatureEvent).filter_by(tenant_id=payload["tenant_id"], contract_id=contract_id).order_by(SignatureEvent.occurred_at.asc()).all()]
