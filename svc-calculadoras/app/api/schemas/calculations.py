from typing import Literal

from pydantic import BaseModel, Field

CalculatorType = Literal["PRAZOS_PROCESSUAIS", "ATUALIZACAO_JUROS", "HONORARIOS", "LIQUIDACAO_CIVEL", "VERBAS_TRABALHISTAS"]


class CalculationRequest(BaseModel):
    tipo: CalculatorType
    titulo: str = Field(default="Memória de cálculo", min_length=3, max_length=180)
    cliente_id: str | None = None
    processo_id: str | None = None
    tabela_parametros_id: str | None = None
    parametros: dict


class ParameterSetCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    tipo: CalculatorType
    vigencia_inicio: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    vigencia_fim: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    parametros: dict
    fonte: str = Field(min_length=3, max_length=500)


class CalculationComposition(BaseModel):
    titulo: str = Field(min_length=3, max_length=180)
    memorias_ids: list[str] = Field(min_length=2, max_length=20)
    processo_id: str | None = None
    cliente_id: str | None = None
