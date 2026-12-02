import hashlib
import json
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.api.dependencies import require_permission
from app.api.schemas.calculations import CalculationComposition, CalculationRequest, ParameterSetCreate
from app.application.use_cases.calculator import calculate_snapshot, consolidate_memories
from app.domain.engines.calculation_engine import CalculationInputError, ENGINE_VERSION
from app.infrastructure.database.models import CalculationMemory, CalculationOutboxEvent, CalculationParameterSet
from app.infrastructure.database.session import get_db

router = APIRouter()


def _effective_parameters(db: Session, body: CalculationRequest, tenant_id: str):
    if not body.tabela_parametros_id:
        return body.parametros, {"origem": "inline", "versao": None}
    table = db.query(CalculationParameterSet).filter_by(id=body.tabela_parametros_id, tenant_id=tenant_id).first()
    if not table or table.calculator_type != body.tipo:
        raise HTTPException(404, "Tabela de parâmetros não encontrada para este tenant e tipo de cálculo")
    reference = body.parametros.get("data_referencia") or body.parametros.get("data_inicio") or datetime.now(timezone.utc).date().isoformat()
    if reference:
        if reference < table.valid_from or (table.valid_until and reference > table.valid_until):
            raise HTTPException(422, "Data de referência fora da vigência da tabela selecionada")
    merged = {**table.parameters, **body.parametros}
    snapshot = {"id": table.id, "nome": table.name, "tipo": table.calculator_type, "versao": table.version,
                "vigencia_inicio": table.valid_from, "vigencia_fim": table.valid_until,
                "fonte": table.source_description, "parametros": table.parameters}
    return merged, snapshot


def _validate_resource_scope(db: Session, process_id: str | None, client_id: str | None, payload: dict):
    tenant_id, role, user_id = payload["tenant_id"], payload.get("role"), payload["sub"]
    if process_id:
        conditions = ["id = :process_id", "tenant_id = :tenant_id"]
        values = {"process_id": process_id, "tenant_id": tenant_id}
        if role == "advogado":
            conditions.extend(["advogado_id = :user_id", "user_id = :user_id"])
            values["user_id"] = user_id
        process = db.execute(text("SELECT id, cliente_id FROM processos WHERE " + " AND ".join(conditions)), values).first()
        if not process:
            raise HTTPException(404, "Processo não encontrado no escopo autorizado")
        if client_id and process.cliente_id != client_id:
            raise HTTPException(422, "Cliente não corresponde ao processo selecionado")
        client_id = client_id or process.cliente_id
    if client_id:
        conditions = ["id = :client_id", "tenant_id = :tenant_id"]
        values = {"client_id": client_id, "tenant_id": tenant_id}
        if role == "advogado":
            conditions.append("advogado_id = :user_id")
            values["user_id"] = user_id
        if not db.execute(text("SELECT id FROM clientes WHERE " + " AND ".join(conditions)), values).first():
            raise HTTPException(404, "Cliente não encontrado no escopo autorizado")
    return client_id


def _memory_dict(row: CalculationMemory):
    return {"id": row.id, "titulo": row.title, "tipo": row.calculator_type, "processo_id": row.process_id,
            "cliente_id": row.client_id, "versao_motor": row.engine_version,
            "parametros": row.input_snapshot, "tabela_parametros": row.parameter_snapshot,
            "resultado": row.result_snapshot, "valor_centavos": row.result_cents,
            "snapshot_sha256": row.snapshot_sha256,
            "criado_em": row.created_at.isoformat() + "Z"}


@router.post("/v1/lex/calculadoras/preview")
@router.post("/k1/lex/calculadoras/preview")
def preview(body: CalculationRequest, db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:execute"))):
    params, table_snapshot = _effective_parameters(db, body, payload["tenant_id"])
    try:
        snapshot = calculate_snapshot(body.tipo, params, table_snapshot)
    except CalculationInputError as exc:
        raise HTTPException(422, str(exc)) from None
    return snapshot


@router.post("/v1/lex/calculadoras/calculos", status_code=201)
@router.post("/k1/lex/calculadoras/calculos", status_code=201)
def create_calculation(body: CalculationRequest, request: Request, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:execute"))):
    tenant_id = payload["tenant_id"]
    if idempotency_key is not None and (not idempotency_key.strip() or len(idempotency_key) > 100):
        raise HTTPException(422, "Idempotency-Key deve conter de 1 a 100 caracteres")
    if idempotency_key:
        previous_event = db.query(CalculationOutboxEvent).filter_by(tenant_id=tenant_id, idempotency_key=f"memoria:{idempotency_key}").first()
        if previous_event:
            previous = db.query(CalculationMemory).filter_by(id=previous_event.memory_id, tenant_id=tenant_id).first()
            if previous:
                return _memory_dict(previous)
    client_id = _validate_resource_scope(db, body.processo_id, body.cliente_id, payload)
    params, table_snapshot = _effective_parameters(db, body, tenant_id)
    try:
        snapshot = calculate_snapshot(body.tipo, params, table_snapshot)
    except CalculationInputError as exc:
        raise HTTPException(422, str(exc)) from None
    memory_id = str(uuid.uuid4())
    result = snapshot["resultado"]
    snapshot_hash = hashlib.sha256(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    row = CalculationMemory(id=memory_id, tenant_id=tenant_id, created_by=payload["sub"], process_id=body.processo_id,
                            client_id=client_id, parameter_set_id=body.tabela_parametros_id, calculator_type=body.tipo,
                            engine_version=ENGINE_VERSION, title=body.titulo,
                            input_snapshot={"tipo": body.tipo, "parametros": params}, parameter_snapshot=table_snapshot,
                            result_snapshot=result, snapshot_sha256=snapshot_hash, result_cents=result.get("valor_centavos"))
    outbox_key = f"memoria:{idempotency_key}" if idempotency_key else f"memoria:{memory_id}"
    db.add(row)
    db.add(CalculationOutboxEvent(tenant_id=tenant_id, memory_id=memory_id, event_type="calculation.memory.created",
                                  idempotency_key=outbox_key,
                                  payload={"memory_id": memory_id, "tenant_id": tenant_id, "actor_user_id": payload["sub"],
                                           "request_id": request.state.request_id, "correlation_id": request.state.correlation_id,
                                           "process_id": body.processo_id,
                                           "client_id": client_id, "type": body.tipo, "engine_version": ENGINE_VERSION,
                                           "result_cents": result.get("valor_centavos")}))
    db.commit()
    db.refresh(row)
    return _memory_dict(row)


@router.post("/v1/lex/calculadoras/calculos/consolidar", status_code=201)
@router.post("/k1/lex/calculadoras/calculos/consolidar", status_code=201)
def consolidate_calculations(body: CalculationComposition, request: Request, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:execute"))):
    tenant_id = payload["tenant_id"]
    if idempotency_key and (not idempotency_key.strip() or len(idempotency_key) > 100):
        raise HTTPException(422, "Idempotency-Key deve conter de 1 a 100 caracteres")
    if len(set(body.memorias_ids)) != len(body.memorias_ids):
        raise HTTPException(422, "A mesma memória não pode ser selecionada mais de uma vez")
    if idempotency_key:
        previous_event = db.query(CalculationOutboxEvent).filter_by(tenant_id=tenant_id, idempotency_key=f"memoria:{idempotency_key}").first()
        if previous_event:
            previous = db.query(CalculationMemory).filter_by(id=previous_event.memory_id, tenant_id=tenant_id).first()
            if previous:
                return _memory_dict(previous)
    memories = db.query(CalculationMemory).filter(CalculationMemory.tenant_id == tenant_id, CalculationMemory.id.in_(body.memorias_ids)).all()
    if len(memories) != len(body.memorias_ids):
        raise HTTPException(404, "Uma ou mais memórias não foram encontradas no tenant")
    linked_processes = {row.process_id for row in memories if row.process_id}
    linked_clients = {row.client_id for row in memories if row.client_id}
    if len(linked_processes) > 1 or len(linked_clients) > 1:
        raise HTTPException(422, "As memórias precisam pertencer ao mesmo processo e cliente")
    process_id = body.processo_id or (next(iter(linked_processes)) if linked_processes else None)
    client_id = body.cliente_id or (next(iter(linked_clients)) if linked_clients else None)
    if linked_processes and process_id not in linked_processes:
        raise HTTPException(422, "Processo informado difere das memórias selecionadas")
    if linked_clients and client_id not in linked_clients:
        raise HTTPException(422, "Cliente informado difere das memórias selecionadas")
    client_id = _validate_resource_scope(db, process_id, client_id, payload)
    try:
        result, table_snapshot, total = consolidate_memories(memories)
    except CalculationInputError as exc:
        raise HTTPException(422, str(exc)) from None
    memory_id = str(uuid.uuid4())
    input_snapshot = {"tipo": "CALCULO_CONSOLIDADO", "memorias_ids": body.memorias_ids}
    canonical = {"tipo": "CALCULO_CONSOLIDADO", "versao_motor": ENGINE_VERSION,
                 "parametros_snapshot": input_snapshot, "tabela_snapshot": table_snapshot, "resultado": result}
    snapshot_hash = hashlib.sha256(json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    row = CalculationMemory(id=memory_id, tenant_id=tenant_id, created_by=payload["sub"], process_id=process_id,
                            client_id=client_id, calculator_type="CALCULO_CONSOLIDADO", engine_version=ENGINE_VERSION,
                            title=body.titulo, input_snapshot=input_snapshot, parameter_snapshot=table_snapshot,
                            result_snapshot=result, snapshot_sha256=snapshot_hash, result_cents=total)
    outbox_key = f"memoria:{idempotency_key}" if idempotency_key else f"memoria:{memory_id}"
    db.add(row)
    db.add(CalculationOutboxEvent(tenant_id=tenant_id, memory_id=memory_id, event_type="calculation.memory.consolidated",
                                  idempotency_key=outbox_key, payload={"memory_id": memory_id, "tenant_id": tenant_id,
                                  "actor_user_id": payload["sub"], "request_id": request.state.request_id,
                                  "correlation_id": request.state.correlation_id,
                                  "process_id": process_id, "client_id": client_id, "type": "CALCULO_CONSOLIDADO",
                                  "component_memories": body.memorias_ids, "result_cents": total}))
    db.commit()
    db.refresh(row)
    return _memory_dict(row)


@router.get("/v1/lex/calculadoras/calculos")
@router.get("/k1/lex/calculadoras/calculos")
def list_calculations(processo_id: str | None = None, db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:read"))):
    query = db.query(CalculationMemory).filter_by(tenant_id=payload["tenant_id"])
    if processo_id:
        query = query.filter_by(process_id=processo_id)
    return [_memory_dict(row) for row in query.order_by(CalculationMemory.created_at.desc()).limit(200).all()]


@router.get("/v1/lex/calculadoras/calculos/{memory_id}")
@router.get("/k1/lex/calculadoras/calculos/{memory_id}")
def get_calculation(memory_id: str, db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:read"))):
    row = db.query(CalculationMemory).filter_by(id=memory_id, tenant_id=payload["tenant_id"]).first()
    if not row:
        raise HTTPException(404, "Memória de cálculo não encontrada")
    return _memory_dict(row)


@router.get("/v1/lex/calculadoras/parametros")
@router.get("/k1/lex/calculadoras/parametros")
def list_parameter_sets(tipo: str | None = None, db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:read"))):
    query = db.query(CalculationParameterSet).filter_by(tenant_id=payload["tenant_id"])
    if tipo:
        query = query.filter_by(calculator_type=tipo)
    rows = query.order_by(CalculationParameterSet.name, CalculationParameterSet.version.desc()).limit(500).all()
    return [{"id": row.id, "nome": row.name, "tipo": row.calculator_type, "versao": row.version,
             "vigencia_inicio": row.valid_from, "vigencia_fim": row.valid_until, "parametros": row.parameters,
             "fonte": row.source_description} for row in rows]


@router.post("/v1/lex/calculadoras/parametros", status_code=201)
@router.post("/k1/lex/calculadoras/parametros", status_code=201)
def create_parameter_set(body: ParameterSetCreate, db: Session = Depends(get_db), payload=Depends(require_permission("calculadoras:write"))):
    try:
        start = date.fromisoformat(body.vigencia_inicio)
        end = date.fromisoformat(body.vigencia_fim) if body.vigencia_fim else None
    except ValueError:
        raise HTTPException(422, "Vigência inválida") from None
    if end and end < start:
        raise HTTPException(422, "vigencia_fim deve ser igual ou posterior à vigencia_inicio")
    latest = db.query(func.max(CalculationParameterSet.version)).filter_by(tenant_id=payload["tenant_id"], name=body.nome, calculator_type=body.tipo).scalar() or 0
    row = CalculationParameterSet(tenant_id=payload["tenant_id"], created_by=payload["sub"], name=body.nome,
                                  calculator_type=body.tipo, version=latest + 1, valid_from=body.vigencia_inicio,
                                  valid_until=body.vigencia_fim, parameters=body.parametros,
                                  source_description=body.fonte)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "nome": row.name, "tipo": row.calculator_type, "versao": row.version,
            "vigencia_inicio": row.valid_from, "vigencia_fim": row.valid_until}


@router.get("/health")
def health():
    return {"status": "ok", "service": "svc-calculadoras"}
