from pydantic import BaseModel
class AudienciaIn(BaseModel):
    processoId: str = ""
    processoTitulo: str = ""
    tipo: str = ""
    dataHora: str = ""
    local: str = ""
    juiz: str | None = None
    partes: str | None = None
    observacoes: str | None = None
    roteiro: str | None = None
    status: str = "agendada"
class AudienciaUpdateIn(AudienciaIn):
    id: str
class AudienciaDeleteIn(BaseModel):
    id: str
