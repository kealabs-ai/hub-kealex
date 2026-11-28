import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.dependencies import auth_guard, verify_token
from app.api.schemas.process_schema import ProcessoIn, ProcessoGetIn, ProcessoUpdate, ProcessoDeleteIn, FaseIn, AvancarFaseIn
from app.application.use_cases.process_access import _scoped_process
from app.application.use_cases.process_presenter import _enrich, _to_dict
from app.application.use_cases.phase_queries import build_next_phases
from app.domain.entities.process_status import StatusEnum
from app.infrastructure.database.models.processo_model import Cliente, Fase, Processo
from app.infrastructure.database.session import get_db
logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/v1/lex/processos/avancar-fase")
@router.post("/k1/lex/processos/avancar-fase")
def avancar_fase(body: AvancarFaseIn, db: Session = Depends(get_db), payload=Depends(auth_guard)):
    try:
        logger.info("[AVANCAR_FASE] Phase update started")
        tenant_id = payload.get("tenant_id")
        
        p = _scoped_process(db, body.processoId, payload)
        if not p:
            logger.warning("[AVANCAR_FASE] Process not found in authorized scope")
            raise HTTPException(404, "Processo nao encontrado")
        logger.info("[AVANCAR_FASE] Process authorization checked")
        
        fases = db.query(Fase).filter_by(processo_id=p.id).order_by(Fase.ordem).all()
        logger.info(f"[AVANCAR_FASE] Total de fases encontradas: {len(fases)}")
        
        if not fases:
            logger.warning("[AVANCAR_FASE] No phases found for authorized process")
            raise HTTPException(400, "Nenhuma fase encontrada para este processo")
        
        if body.faseAtual < 0 or body.faseAtual >= len(fases):
            logger.warning("[AVANCAR_FASE] Invalid phase transition requested")
            raise HTTPException(400, f"Nenhuma prÃƒÂ³xima fase disponÃƒÂ­vel")
        
        logger.info(f"[AVANCAR_FASE] Atualizando status das fases...")
        for i, fase in enumerate(fases):
            if i < body.faseAtual:
                fase.status = "concluida"
                if not fase.data_conclusao:
                    fase.data_conclusao = datetime.utcnow()
                logger.debug("[AVANCAR_FASE] Phase index %s marked complete", i)
            elif i == body.faseAtual:
                fase.status = "ativa"
                logger.debug("[AVANCAR_FASE] Phase index %s marked active", i)
            else:
                fase.status = "futura"
                logger.debug("[AVANCAR_FASE] Phase index %s marked pending", i)
            db.add(fase)
        
        p.fase_atual = body.faseAtual
        p.updated_at = datetime.utcnow()
        db.add(p)
        logger.info(f"[AVANCAR_FASE] Fazendo commit das mudancas...")
        db.commit()
        logger.info(f"[AVANCAR_FASE] Avanco de fase realizado com sucesso")
        
        p_atualizado = db.query(Processo).filter_by(id=p.id).first()
        cliente = db.query(Cliente).filter_by(id=p_atualizado.cliente_id).first()
        return _to_dict(p_atualizado, cliente)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("[AVANCAR_FASE] Request failed type=%s", type(e).__name__)
        db.rollback()
        raise HTTPException(500, "Erro interno ao avancar fase")
@router.post("/v1/lex/processos/{processo_id}/proximas-fases")
@router.post("/k1/lex/processos/{processo_id}/proximas-fases")
def proximas_fases(processo_id: str, db: Session = Depends(get_db), payload=Depends(verify_token)):
    tenant_id = payload.get("tenant_id")
    p = _scoped_process(db, processo_id, payload)
    if not p:
        raise HTTPException(404, "Processo nao encontrado")
    
    fases = db.query(Fase).filter_by(processo_id=processo_id).order_by(Fase.ordem).all()
    return build_next_phases(fases, p.fase_atual)

@router.get("/v1/lex/processos/{processo_id}/debug-fases")
@router.get("/k1/lex/processos/{processo_id}/debug-fases")
def debug_fases(processo_id: str, db: Session = Depends(get_db), payload=Depends(verify_token)):
    logger.info("[DEBUG_FASES] Phase diagnostic requested")
    tenant_id = payload.get("tenant_id")
    
    p = _scoped_process(db, processo_id, payload)
    if not p:
        logger.warning("[DEBUG_FASES] Process not found in authorized scope")
        raise HTTPException(404, "Processo nao encontrado")
    
    logger.info("[DEBUG_FASES] Process authorization checked")
    
    fases = db.query(Fase).filter_by(processo_id=processo_id).order_by(Fase.ordem).all()
    logger.info(f"[DEBUG_FASES] Total de fases encontradas: {len(fases)}")
    
    fases_info = []
    for f in fases:
        info = {
            "id": f.id,
            "processo_id": f.processo_id,
            "label": f.label,
            "ordem": f.ordem,
            "status": f.status,
            "data_conclusao": f.data_conclusao.isoformat() if f.data_conclusao else None,
            "created_at": f.created_at.isoformat(),
            "updated_at": f.updated_at.isoformat()
        }
        fases_info.append(info)
        logger.debug("[DEBUG_FASES] Phase diagnostic record")
    
    return {
        "processo_id": processo_id,
        "processo_numero": p.numero,
        "fase_atual": p.fase_atual,
        "total_fases": len(fases),
        "fases": fases_info
    }

