from typing import Literal

from pydantic import BaseModel, Field


ContractKind = Literal["CONTRATO_HONORARIOS", "PROCURACAO", "TERMO_ADESAO", "ADITIVO", "OUTROS"]


class ContractCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    kind: ContractKind
    client_id: str
    process_id: str | None = None
    template_id: str | None = None
    content: str = Field(min_length=10)
    expiration_days: int = Field(default=15, ge=1, le=90)
    signers: list["SignerInput"] = Field(default_factory=list)
    sequential_signing: bool = True
    financial_terms: dict | None = None


class SignerInput(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    email: str = Field(max_length=254)
    role: Literal["OUTORGANTE_CLIENTE", "ADVOGADO", "TESTEMUNHA", "REPRESENTANTE_LEGAL"]
    order_index: int = Field(default=1, ge=1)


class SignatureInput(BaseModel):
    accepted_terms: bool
    authentication_evidence: dict = Field(default_factory=dict)


class SignerInput(BaseModel):
    name: str
    email: str
    role: str
    order_index: int = 1


ContractCreate.model_rebuild()
