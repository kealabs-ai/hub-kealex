from typing import Literal

from pydantic import BaseModel, Field

IntimacaoStatus = Literal["nova", "lida", "respondida", "ignorada"]


class IntimacaoIn(BaseModel):
    processoId: str | None = None
    processoNumero: str | None = Field(default=None, max_length=50)
    processoTitulo: str | None = Field(default=None, max_length=255)
    diario: str = Field(min_length=1, max_length=255)
    dataPublicacao: str = Field(min_length=1, max_length=40)
    conteudo: str
    resumoIA: str | None = None
    prazoCalculado: str | None = Field(default=None, max_length=40)
    status: IntimacaoStatus = "nova"


class IntimacaoUpdateIn(BaseModel):
    processoId: str | None = None
    processoNumero: str | None = Field(default=None, max_length=50)
    processoTitulo: str | None = Field(default=None, max_length=255)
    diario: str | None = Field(default=None, min_length=1, max_length=255)
    dataPublicacao: str | None = Field(default=None, min_length=1, max_length=40)
    conteudo: str | None = None
    resumoIA: str | None = None
    prazoCalculado: str | None = Field(default=None, max_length=40)
    status: IntimacaoStatus | None = None
