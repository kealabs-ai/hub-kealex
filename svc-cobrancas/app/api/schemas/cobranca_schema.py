from typing import Optional

from pydantic import BaseModel, SecretStr


class CobrancaIn(BaseModel):
    processoId: str
    clienteId: str
    valorCentavos: int
    dataVencimento: Optional[str] = None


class CreditCardIn(BaseModel):
    holderName: str
    number: SecretStr
    expiryMonth: str
    expiryYear: str
    ccv: SecretStr


class CreditCardHolderInfoIn(BaseModel):
    name: str
    email: str
    cpfCnpj: str
    postalCode: str
    addressNumber: str
    addressComplement: Optional[str] = None
    phone: str


class PagamentoIn(BaseModel):
    cobrancaId: str
    customer: str
    billingType: str
    description: Optional[str] = None
    # Cartao e informado somente na pagina hospedada pelo Asaas.
    creditCardToken: Optional[SecretStr] = None
    creditCard: Optional[CreditCardIn] = None
    creditCardHolderInfo: Optional[CreditCardHolderInfoIn] = None


class CriarClientePagadorIn(BaseModel):
    cobrancaId: str
    name: str
    email: str
    cpfCnpj: str
    postalCode: str
    addressNumber: str
    phone: Optional[str] = None
