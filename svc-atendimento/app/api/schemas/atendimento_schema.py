import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class AtendimentoCreateIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    telefone: str = Field(min_length=10, max_length=20)
    horario: datetime
    descricao: str = Field(min_length=5, max_length=2000)

    @field_validator("nome", "descricao")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Campo obrigatório")
        return stripped

    @field_validator("horario")
    @classmethod
    def _require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Informe o horário com fuso, por exemplo 2026-12-28T10:00:00Z")
        return value

    @field_validator("telefone")
    @classmethod
    def _digits_only(cls, value: str) -> str:
        digits = re.sub(r"\D", "", value)
        if len(digits) not in (10, 11):
            raise ValueError("Telefone deve ter 10 ou 11 dígitos")
        return digits
