import re
import uuid as uuid_module
from datetime import timezone

from fastapi import APIRouter
from sqlalchemy import or_, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.legacy_context import (
    Audiencia,
    AudienciaIn,
    AudienciaUpdateIn,
    Cliente,
    Depends,
    Documento,
    Fase,
    HTTPException,
    Honorario,
    Intimacao,
    IntimacaoIn,
    IntimacaoUpdateIn,
    KEALEX_DATABASE_URL,
    Prazo,
    Processo,
    ProcessoDeleteIn,
    Session,
    Usuario,
    _audiencia_to_dict,
    _intimacao_to_dict,
    _require_admin,
    datetime,
    get_db,
    make_url,
    uuid,
    verify_token,
)
router = APIRouter()
_INTERNAL_ROLES = {"admin", "escritorio", "advogado", "juridico"}


def _require_internal_role(payload: dict) -> None:
    if payload.get("role") not in _INTERNAL_ROLES:
        raise HTTPException(status_code=403, detail="Acesso negado")


def _central_honorarios_query(db: Session, payload: dict):
    _require_internal_role(payload)
    query = db.query(Honorario).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.join(
            Processo,
            (Processo.id == Honorario.processo_id)
            & (Processo.tenant_id == Honorario.tenant_id),
        ).filter(Processo.advogado_id == payload.get("sub"), Processo.user_id == payload.get("sub"))
    return query


def _central_prazos_query(db: Session, payload: dict):
    _require_internal_role(payload)
    query = db.query(Prazo).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.join(
            Processo,
            (Processo.id == Prazo.processo_id)
            & (Processo.tenant_id == Prazo.tenant_id),
        ).filter(Processo.advogado_id == payload.get("sub"), Processo.user_id == payload.get("sub"))
    return query


def _central_clientes_query(db: Session, payload: dict):
    _require_internal_role(payload)
    query = db.query(Cliente).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.filter_by(advogado_id=payload.get("sub"))
    return query


def _central_documentos_query(db: Session, payload: dict):
    _require_internal_role(payload)
    return db.query(Documento).filter_by(
        tenant_id=payload.get("tenant_id"),
        user_id=payload.get("sub"),
    )


def _documento_to_dict(documento: Documento) -> dict:
    return {
        "id": documento.id,
        "tenantId": documento.tenant_id,
        "userId": documento.user_id,
        "escritorioId": documento.escritorio_id,
        "processoId": documento.processo_id,
        "nome": documento.nome,
        "tipo": documento.tipo,
        "status": documento.status,
        "urlArquivo": documento.url_arquivo,
        "tamanhoBytes": documento.tamanho_bytes,
        "createdAt": documento.created_at.isoformat() if documento.created_at else None,
        "updatedAt": documento.updated_at.isoformat() if documento.updated_at else None,
    }


def _audit_central_document(db: Session, file_id: str | None, payload: dict, action: str) -> None:
    db.execute(
        text(
            "INSERT INTO kealex_file_audit_events "
            "(id, tenant_id, actor_id, file_id, action, occurred_at) "
            "VALUES (:id, :tenant_id, :actor_id, :file_id, :action, :occurred_at)"
        ),
        {
            "id": str(uuid_module.uuid4()),
            "tenant_id": payload["tenant_id"],
            "actor_id": payload["sub"],
            "file_id": file_id,
            "action": action,
            "occurred_at": datetime.now(timezone.utc),
        },
    )


def _central_owned_events_query(db: Session, model, payload: dict):
    _require_internal_role(payload)
    query = db.query(model).filter_by(tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        owned_processes = db.query(Processo.id).filter(
            Processo.tenant_id == payload.get("tenant_id"),
            Processo.advogado_id == payload.get("sub"),
            Processo.user_id == payload.get("sub"),
        )
        query = query.filter(or_(model.user_id == payload.get("sub"), model.processo_id.in_(owned_processes)))
    return query


def _central_validate_event_process(db: Session, process_id: str | None, payload: dict) -> None:
    if not process_id:
        return
    query = db.query(Processo).filter_by(id=process_id, tenant_id=payload.get("tenant_id"))
    if payload.get("role") == "advogado":
        query = query.filter_by(advogado_id=payload.get("sub"), user_id=payload.get("sub"))
    if not query.first():
        raise HTTPException(status_code=404, detail="Processo nao encontrado no escopo autorizado")


@router.get("/k1/lex/debug/fases/{processo_id}")
def debug_fases(processo_id: str, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    process_query = db.query(Processo).filter_by(id=processo_id, tenant_id=payload.get("tenant_id"))
    if payload.get("role") in {"advogado", "juridico"}:
        process_query = process_query.filter_by(advogado_id=payload.get("sub"))
    p = process_query.first()
    if not p:
        raise HTTPException(status_code=404, detail="Processo nao encontrado")
    
    fases = db.query(Fase).filter_by(processo_id=processo_id).all()
    return {
        "processo_id": processo_id,
        "processo_numero": p.numero,
        "total_fases": len(fases),
        "fases": [{"id": f.id, "label": f.label, "ordem": f.ordem, "status": f.status} for f in fases]
    }


@router.get("/clientes")
@router.get("/k1/lex/clientes")
def list_clientes(db: Session = Depends(get_db), payload=Depends(verify_token)):
    return [{"id": c.id, "tenantId": c.tenant_id, "nome": c.nome, "email": c.email} for c in _central_clientes_query(db, payload).all()]


@router.post("/clientes", status_code=201)
@router.post("/k1/lex/clientes", status_code=201)
def create_cliente(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    tenant_id = payload.get("tenant_id")
    c = Cliente(id=str(uuid.uuid4()), tenant_id=tenant_id, advogado_id=payload["sub"],
                nome=body.get("nome"), email=body.get("email"))
    db.add(c); db.commit(); db.refresh(c)
    return {"id": c.id, "tenantId": c.tenant_id, "nome": c.nome, "email": c.email}


@router.get("/documentos")
@router.get("/k1/lex/documentos")
def list_documentos(db: Session = Depends(get_db), payload=Depends(verify_token)):
    docs = _central_documentos_query(db, payload).all()
    result = [_documento_to_dict(documento) for documento in docs]
    _audit_central_document(db, None, payload, "metadata_list")
    db.commit()
    return result


@router.post("/documentos/get")
@router.post("/k1/lex/documentos/get")
def get_documento(body: ProcessoDeleteIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    documento = _central_documentos_query(db, payload).filter_by(id=body.id).first()
    if not documento:
        raise HTTPException(status_code=404, detail="Documento nao encontrado")
    result = _documento_to_dict(documento)
    _audit_central_document(db, documento.stored_file_id, payload, "metadata_access")
    db.commit()
    return result


@router.post("/documentos/by-processo")
@router.post("/k1/lex/documentos/by-processo")
def list_documentos_by_processo(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    processo_id = body.get("processoId")
    if not processo_id:
        raise HTTPException(status_code=400, detail="processoId obrigatorio")
    documentos = _central_documentos_query(db, payload).filter_by(processo_id=processo_id).all()
    result = [_documento_to_dict(documento) for documento in documentos]
    _audit_central_document(db, None, payload, "metadata_list")
    db.commit()
    return result


@router.post("/documentos", status_code=201)
@router.post("/k1/lex/documentos", status_code=201)
def create_documento(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    tenant_id = payload.get("tenant_id")
    process_query = db.query(Processo).filter_by(id=body.get("processoId"), tenant_id=tenant_id)
    if payload.get("role") == "advogado":
        process_query = process_query.filter_by(advogado_id=payload.get("sub"), user_id=payload.get("sub"))
    processo = process_query.first()
    if not processo:
        raise HTTPException(status_code=404, detail="Processo não encontrado no escopo autorizado")
    stored_file_match = re.fullmatch(r"/v1/lex/arquivos/([0-9a-fA-F-]{36})", body.get("urlArquivo", ""))
    if not stored_file_match:
        raise HTTPException(status_code=422, detail="Documento deve referenciar arquivo enviado ao storage privado")
    try:
        file_id = str(uuid_module.UUID(stored_file_match.group(1)))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Identificador de arquivo invalido") from exc
    try:
        stored_file = db.execute(
            text(
                "SELECT tenant_id, uploaded_by_id, process_id, size_bytes, deleted_at "
                "FROM kealex_stored_files WHERE id = :file_id"
            ),
            {"file_id": file_id},
        ).mappings().first()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Metadados do storage nao estao disponiveis") from None
    if (
        not stored_file
        or stored_file["tenant_id"] != tenant_id
        or stored_file["uploaded_by_id"] != payload.get("sub")
        or stored_file["process_id"] != body.get("processoId")
        or stored_file["deleted_at"] is not None
    ):
        raise HTTPException(status_code=404, detail="Arquivo nao encontrado no escopo autorizado")

    existing = _central_documentos_query(db, payload).filter_by(
        processo_id=body.get("processoId"),
        stored_file_id=file_id,
    ).first()
    if existing:
        result = _documento_to_dict(existing)
        _audit_central_document(db, file_id, payload, "link_replay")
        db.commit()
        return result

    d = Documento(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        user_id=payload["sub"],
        escritorio_id=processo.escritorio_id,
        processo_id=body.get("processoId"),
        uploadado_por_id=payload["sub"],
        nome=body.get("nome"),
        tipo=body.get("tipo", "outro"),
        url_arquivo=body.get("urlArquivo", ""),
        stored_file_id=file_id,
        status="pendente",
        tamanho_bytes=stored_file["size_bytes"]
    )
    db.add(d)
    try:
        _audit_central_document(db, file_id, payload, "link")
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _central_documentos_query(db, payload).filter_by(
            processo_id=body.get("processoId"),
            stored_file_id=file_id,
        ).first()
        if existing:
            _audit_central_document(db, file_id, payload, "link_replay")
            db.commit()
            return _documento_to_dict(existing)
        raise
    db.refresh(d)
    return _documento_to_dict(d)


@router.post("/documentos/update")
@router.post("/k1/lex/documentos/update")
def update_documento(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    documento = _central_documentos_query(db, payload).filter_by(id=body.get("id")).first()
    if not documento:
        raise HTTPException(status_code=404, detail="Documento nao encontrado")
    unknown = set(body) - {"id", "processoId", "urlArquivo", "nome", "tipo", "status"}
    if unknown:
        raise HTTPException(status_code=422, detail="Campo de documento nao permitido")
    if "processoId" in body and body["processoId"] != documento.processo_id:
        raise HTTPException(status_code=422, detail="O processo do documento e imutavel")
    if "urlArquivo" in body and body["urlArquivo"] != documento.url_arquivo:
        raise HTTPException(status_code=422, detail="A referencia do arquivo e imutavel")
    allowed_types = {"peticao", "contrato", "comprovante", "outro"}
    allowed_statuses = {"pendente", "aprovado", "rejeitado"}
    if not ({"nome", "tipo", "status"} & body.keys()):
        raise HTTPException(status_code=400, detail="Informe um campo editavel para atualizar")
    updates = {}
    if "nome" in body:
        name = body["nome"]
        if not isinstance(name, str) or not name.strip() or len(name) > 255:
            raise HTTPException(status_code=422, detail="Nome de documento invalido")
        updates["nome"] = name.strip()
    if "tipo" in body:
        if body["tipo"] not in allowed_types:
            raise HTTPException(status_code=422, detail="Tipo de documento invalido")
        updates["tipo"] = body["tipo"]
    if "status" in body:
        if body["status"] not in allowed_statuses:
            raise HTTPException(status_code=422, detail="Status de documento invalido")
        updates["status"] = body["status"]
    for field, value in updates.items():
        setattr(documento, field, value)
    documento.updated_at = datetime.utcnow()
    _audit_central_document(db, documento.stored_file_id, payload, "metadata_update")
    db.commit()
    db.refresh(documento)
    return _documento_to_dict(documento)


@router.post("/documentos/delete")
@router.post("/k1/lex/documentos/delete")
def delete_documento(body: ProcessoDeleteIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    documento = _central_documentos_query(db, payload).filter_by(id=body.id).first()
    if not documento:
        raise HTTPException(status_code=404, detail="Documento nao encontrado")
    _audit_central_document(
        db,
        documento.stored_file_id,
        payload,
        "unlink" if documento.stored_file_id else "metadata_delete",
    )
    db.delete(documento)
    db.commit()
    return {"ok": True}


@router.get("/financeiro")
@router.get("/k1/lex/financeiro")
def list_financeiro(db: Session = Depends(get_db), payload=Depends(verify_token)):
    honorarios = _central_honorarios_query(db, payload).all()
    return [{"id": h.id, "descricao": h.descricao, "valorCentavos": h.valor_centavos, "status": h.status, "processoId": h.processo_id} for h in honorarios]


@router.post("/financeiro", status_code=201)
@router.post("/k1/lex/financeiro", status_code=201)
def create_honorario(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    tenant_id = payload.get("tenant_id")
    process_query = db.query(Processo).filter_by(id=body.get("processoId"), tenant_id=tenant_id)
    if payload.get("role") == "advogado":
        process_query = process_query.filter_by(advogado_id=payload.get("sub"), user_id=payload.get("sub"))
    processo = process_query.first()
    cliente_id = body.get("clienteId")
    cliente = db.query(Cliente).filter_by(id=cliente_id, tenant_id=tenant_id).first()
    if not processo or processo.cliente_id != cliente_id or not cliente:
        raise HTTPException(status_code=404, detail="Processo ou cliente não encontrado no escopo autorizado")
    if payload.get("role") == "advogado" and cliente.advogado_id != payload.get("sub"):
        raise HTTPException(status_code=404, detail="Processo ou cliente não encontrado no escopo autorizado")
    h = Honorario(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        user_id=payload["sub"],
        processo_id=body.get("processoId"),
        cliente_id=body.get("clienteId"),
        descricao=body.get("descricao", ""),
        valor_centavos=body.get("valorCentavos", 0),
        status="pendente"
    )
    db.add(h)
    db.commit()
    db.refresh(h)
    return {"id": h.id, "tenantId": h.tenant_id, "descricao": h.descricao, "valorCentavos": h.valor_centavos, "status": h.status}


@router.get("/financeiro/dashboard")
@router.get("/k1/lex/financeiro/dashboard")
def financeiro_dashboard(db: Session = Depends(get_db), payload=Depends(verify_token)):
    honorarios = _central_honorarios_query(db, payload).all()
    total_pago = sum(h.valor_centavos for h in honorarios if h.status == "pago")
    total_pendente = sum(h.valor_centavos for h in honorarios if h.status == "pendente")
    total_vencido = sum(h.valor_centavos for h in honorarios if h.status == "vencido")
    return {"totalPago": total_pago, "totalPendente": total_pendente, "totalVencido": total_vencido, "totalGeral": total_pago + total_pendente + total_vencido}


@router.get("/prazos")
@router.get("/k1/lex/prazos")
def list_prazos(db: Session = Depends(get_db), payload=Depends(verify_token)):
    prazos = _central_prazos_query(db, payload).all()
    return [{"id": p.id, "titulo": p.titulo, "dataVencimento": p.data_vencimento, "status": p.status, "processoId": p.processo_id} for p in prazos]


@router.post("/prazos", status_code=201)
@router.post("/k1/lex/prazos", status_code=201)
def create_prazo(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    tenant_id = payload.get("tenant_id")
    _require_internal_role(payload)
    process_query = db.query(Processo).filter_by(id=body.get("processoId"), tenant_id=tenant_id)
    if payload.get("role") == "advogado":
        process_query = process_query.filter_by(advogado_id=payload.get("sub"), user_id=payload.get("sub"))
    processo = process_query.first()
    if not processo:
        raise HTTPException(status_code=404, detail="Processo não encontrado no escopo autorizado")
    p = Prazo(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        user_id=payload["sub"],
        escritorio_id=processo.escritorio_id,
        processo_id=body.get("processoId"),
        titulo=body.get("titulo"),
        descricao=body.get("descricao", ""),
        data_vencimento=body.get("dataVencimento"),
        status="pendente"
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "tenantId": p.tenant_id, "titulo": p.titulo, "dataVencimento": p.data_vencimento, "status": p.status}


@router.post("/prazos/vencendo")
@router.post("/k1/lex/prazos/vencendo")
def prazos_vencendo(body: dict = None, db: Session = Depends(get_db), payload=Depends(verify_token)):
    query = _central_prazos_query(db, payload)
    dias = body.get("dias", 7) if body else 7
    from datetime import date, timedelta
    hoje = date.today().isoformat()
    limite = (date.today() + timedelta(days=dias)).isoformat()
    prazos = query.filter(
        Prazo.data_vencimento >= hoje,
        Prazo.data_vencimento <= limite,
        Prazo.status == "pendente"
    ).all()
    return [{"id": p.id, "titulo": p.titulo, "dataVencimento": p.data_vencimento, "diasRestantes": (date.fromisoformat(p.data_vencimento) - date.today()).days} for p in prazos]


@router.get("/intimacoes")
@router.get("/k1/lex/intimacoes")
def list_intimacoes(db: Session = Depends(get_db), payload=Depends(verify_token)):
    rows = _central_owned_events_query(db, Intimacao, payload).order_by(Intimacao.data_publicacao.desc(), Intimacao.created_at.desc()).all()
    return [_intimacao_to_dict(row) for row in rows]


@router.post("/intimacoes", status_code=201)
@router.post("/k1/lex/intimacoes", status_code=201)
def create_intimacao(body: IntimacaoIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    data = body.model_dump()
    _central_validate_event_process(db, data.get("processoId"), payload)
    row = Intimacao(
        id=str(uuid.uuid4()),
        tenant_id=payload.get("tenant_id"),
        user_id=payload.get("sub"),
        processo_id=data["processoId"],
        processo_numero=data["processoNumero"],
        processo_titulo=data["processoTitulo"],
        diario=data["diario"].strip(),
        data_publicacao=data["dataPublicacao"],
        conteudo=data["conteudo"],
        resumo_ia=data["resumoIA"],
        prazo_calculado=data["prazoCalculado"],
        status=data["status"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _intimacao_to_dict(row)


@router.patch("/intimacoes/{intimacao_id}")
@router.patch("/k1/lex/intimacoes/{intimacao_id}")
def update_intimacao(intimacao_id: str, body: IntimacaoUpdateIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _central_owned_events_query(db, Intimacao, payload).filter_by(id=intimacao_id).first()
    if not row:
        raise HTTPException(404, "Intimação não encontrada")
    data = body.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(400, "Informe ao menos um campo para atualizar")
    if "processoId" in data:
        _central_validate_event_process(db, data["processoId"], payload)
    fields = {
        "processoId": "processo_id",
        "processoNumero": "processo_numero",
        "processoTitulo": "processo_titulo",
        "dataPublicacao": "data_publicacao",
        "resumoIA": "resumo_ia",
        "prazoCalculado": "prazo_calculado",
    }
    for name, value in data.items():
        if name in {"diario", "dataPublicacao", "conteudo", "status"} and value is None:
            raise HTTPException(400, f"O campo {name} não pode ser nulo")
        if name == "diario":
            value = value.strip()
        setattr(row, fields.get(name, name), value)
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return _intimacao_to_dict(row)


@router.delete("/intimacoes/{intimacao_id}")
@router.delete("/k1/lex/intimacoes/{intimacao_id}")
def delete_intimacao(intimacao_id: str, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _central_owned_events_query(db, Intimacao, payload).filter_by(id=intimacao_id).first()
    if not row:
        raise HTTPException(404, "Intimação não encontrada")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/audiencias")
@router.get("/k1/lex/audiencias")
def list_audiencias(db: Session = Depends(get_db), payload=Depends(verify_token)):
    rows = _central_owned_events_query(db, Audiencia, payload).order_by(Audiencia.data_hora.asc()).all()
    return [_audiencia_to_dict(row) for row in rows]


@router.post("/audiencias", status_code=201)
@router.post("/k1/lex/audiencias", status_code=201)
def create_audiencia(body: AudienciaIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    _central_validate_event_process(db, body.processoId or None, payload)
    row = Audiencia(
        tenant_id=payload.get("tenant_id"), user_id=payload.get("sub"),
        processo_id=body.processoId or None, processo_titulo=body.processoTitulo,
        tipo=body.tipo, data_hora=body.dataHora, local=body.local,
        juiz=body.juiz, partes=body.partes, observacoes=body.observacoes,
        roteiro=body.roteiro, status=body.status or "agendada",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _audiencia_to_dict(row)


@router.post("/audiencias/update")
@router.post("/k1/lex/audiencias/update")
def update_audiencia(body: AudienciaUpdateIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _central_owned_events_query(db, Audiencia, payload).filter_by(id=body.id).first()
    if not row:
        raise HTTPException(404, "Audiência não encontrada")
    data = body.model_dump(exclude_unset=True, exclude={"id"})
    if "processoId" in data:
        _central_validate_event_process(db, data["processoId"] or None, payload)
    fields = {"processoId": "processo_id", "processoTitulo": "processo_titulo", "dataHora": "data_hora"}
    for name, value in data.items():
        setattr(row, fields.get(name, name), value or None if name in {"juiz", "partes", "observacoes", "roteiro"} else value)
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return _audiencia_to_dict(row)


@router.post("/audiencias/delete")
@router.post("/k1/lex/audiencias/delete")
def delete_audiencia(body: ProcessoDeleteIn, db: Session = Depends(get_db), payload=Depends(verify_token)):
    row = _central_owned_events_query(db, Audiencia, payload).filter_by(id=body.id).first()
    if not row:
        raise HTTPException(404, "Audiência não encontrada")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/usuarios")
@router.get("/k1/lex/usuarios")
def list_usuarios(db: Session = Depends(get_db), payload=Depends(verify_token)):
    _require_internal_role(payload)
    tenant_id = payload.get("tenant_id")
    return [{"id": u.id, "tenantId": u.tenant_id, "nome": u.nome, "email": u.email, "role": u.role} for u in db.query(Usuario).filter_by(tenant_id=tenant_id).all()]


@router.get("/escritorios")
@router.get("/k1/lex/escritorios")
def list_escritorios(db: Session = Depends(get_db), payload=Depends(verify_token)):
    return {"data": [], "message": "Escritórios - use serviço svc-escritorios"}


@router.get("/configuracoes/geral")
@router.get("/k1/lex/configuracoes/geral")
def get_configuracoes_geral(db: Session = Depends(get_db), payload=Depends(verify_token)):
    tenant_id = payload.get("tenant_id")
    return {
        "tenantId": tenant_id,
        "theme": "light",
        "language": "pt-BR",
        "timezone": "America/Sao_Paulo",
        "notificacoes": True
    }


@router.post("/configuracoes/geral")
@router.post("/k1/lex/configuracoes/geral")
def save_configuracoes_geral(body: dict, db: Session = Depends(get_db), payload=Depends(verify_token)):
    return {"success": True, "message": "Configurações salvas", "data": body}


@router.get("/k1/lex/admin/config/env")
def get_database_env(payload=Depends(_require_admin)):
    """Retorna valores das variáveis de ambiente do banco de dados"""
    database_url = make_url(KEALEX_DATABASE_URL)
    return {
        "host": database_url.host or "",
        "port": str(database_url.port or ""),
        "name": database_url.database or "",
        "configured": bool(database_url.host and database_url.database),
    }
