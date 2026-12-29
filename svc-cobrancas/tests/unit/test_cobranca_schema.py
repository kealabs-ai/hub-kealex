import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.routes.cobrancas_routes import criar_cliente_pagador, criar_cobranca, criar_pagamento
from app.api.schemas.cobranca_schema import CobrancaIn, CriarClientePagadorIn, PagamentoIn
from app.application.use_cases.cobranca_support import build_asaas_payload, validate_charge_scope


class CobrancaSchemaTests(unittest.TestCase):
    def test_create_charge_schema_preserves_api_field_names(self):
        charge = CobrancaIn.model_validate(
            {"processoId": "process-1", "clienteId": "client-1", "valorCentavos": 1250}
        )
        self.assertEqual(charge.processoId, "process-1")
        self.assertEqual(charge.valorCentavos, 1250)
        self.assertIsNone(charge.dataVencimento)

    def test_payment_schema_accepts_pix_and_customer_fields(self):
        payment = PagamentoIn.model_validate(
            {"cobrancaId": "charge-1", "customer": "cus_1", "billingType": "PIX"}
        )
        self.assertEqual(payment.cobrancaId, "charge-1")
        self.assertEqual(payment.billingType, "PIX")

    def test_payment_schema_accepts_boleto_and_keeps_billing_type(self):
        payment = PagamentoIn.model_validate(
            {"cobrancaId": "charge-1", "customer": "cus_1", "billingType": "BOLETO"}
        )
        charge = type("Charge", (), {"valor_centavos": 1250, "data_vencimento": None, "id": "charge-1"})()
        payload = build_asaas_payload(payment, charge)
        self.assertEqual(payload["billingType"], "BOLETO")
        self.assertEqual(payload["value"], 12.5)

    def test_hosted_card_payment_payload_contains_no_card_data(self):
        payment = PagamentoIn.model_validate({
            "cobrancaId": "charge-1", "customer": "cus_1", "billingType": "CREDIT_CARD"
        })
        charge = type("Charge", (), {"valor_centavos": 1250, "data_vencimento": None, "id": "charge-1"})()
        payload = build_asaas_payload(payment, charge)
        self.assertEqual(payload["billingType"], "CREDIT_CARD")
        self.assertNotIn("creditCard", payload)
        self.assertNotIn("creditCardToken", payload)
        self.assertNotIn("creditCardHolderInfo", payload)

    def test_payment_endpoint_rejects_client_supplied_card_data(self):
        payment = PagamentoIn.model_validate({
            "cobrancaId": "charge-1", "customer": "cus_1", "billingType": "CREDIT_CARD",
            "creditCard": {"holderName": "Test", "number": "4111111111111111",
                           "expiryMonth": "12", "expiryYear": "2030", "ccv": "123"},
            "creditCardHolderInfo": {"name": "Test", "email": "test@example.com",
                                     "cpfCnpj": "12345678901", "postalCode": "12345678",
                                     "addressNumber": "1", "phone": "11999999999"},
        })
        with self.assertRaises(HTTPException) as error:
            criar_pagamento(payment, object(), {"tenant_id": "tenant-a"})
        self.assertEqual(error.exception.status_code, 400)
        self.assertNotIn("4111111111111111", str(payment))
        self.assertNotIn("987", str(payment))

    def test_payment_schema_masks_card_secrets_in_repr(self):
        payment = PagamentoIn.model_validate({
            "cobrancaId": "charge-1", "customer": "cus_1", "billingType": "CREDIT_CARD",
            "creditCardToken": "private-token",
            "creditCard": {"holderName": "Test", "number": "4111111111111111",
                           "expiryMonth": "12", "expiryYear": "2030", "ccv": "987"},
        })

        representation = str(payment)
        self.assertNotIn("private-token", representation)
        self.assertNotIn("4111111111111111", representation)
        self.assertNotIn("987", representation)


class ChargeScopeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE processos (id TEXT PRIMARY KEY, tenant_id TEXT, "
                "user_id TEXT, advogado_id TEXT, cliente_id TEXT)"
            ))
            connection.execute(text(
                "CREATE TABLE clientes (id TEXT PRIMARY KEY, tenant_id TEXT, advogado_id TEXT)"
            ))
            connection.execute(text(
                "INSERT INTO processos VALUES "
                "('p-a','tenant-a','lawyer-a','lawyer-a','c-a'), "
                "('p-b','tenant-b','lawyer-b','lawyer-b','c-b'), "
                "('p-other-lawyer','tenant-a','lawyer-b','lawyer-b','c-other-lawyer')"
            ))
            connection.execute(text(
                "INSERT INTO clientes VALUES "
                "('c-a','tenant-a','lawyer-a'), "
                "('c-b','tenant-b','lawyer-b'), "
                "('c-other-lawyer','tenant-a','lawyer-b'), "
                "('c-unrelated','tenant-a','lawyer-a')"
            ))
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def payload(self, role="advogado", tenant_id="tenant-a", user_id="lawyer-a"):
        return {"role": role, "tenant_id": tenant_id, "sub": user_id}

    def test_lawyer_can_link_owned_process_and_primary_client(self):
        validate_charge_scope(self.db, self.payload(), "p-a", "c-a")

    def test_cross_tenant_process_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(), "p-b", "c-a")
        self.assertEqual(error.exception.status_code, 404)

    def test_cross_tenant_client_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(), "p-a", "c-b")
        self.assertEqual(error.exception.status_code, 404)

    def test_lawyer_cannot_link_another_lawyers_records_in_same_tenant(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(), "p-other-lawyer", "c-other-lawyer")
        self.assertEqual(error.exception.status_code, 404)

    def test_charge_client_must_match_the_process_primary_client(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(), "p-a", "c-unrelated")
        self.assertEqual(error.exception.status_code, 404)

    def test_admin_is_still_limited_to_claimed_tenant(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(role="admin"), "p-b", "c-b")
        self.assertEqual(error.exception.status_code, 404)

    def test_client_role_cannot_create_a_charge(self):
        with self.assertRaises(HTTPException) as error:
            validate_charge_scope(self.db, self.payload(role="cliente"), "p-a", "c-a")
        self.assertEqual(error.exception.status_code, 403)


class ChargeCreationEndpointTests(unittest.TestCase):
    def test_client_role_receives_forbidden_and_no_write(self):
        class SessionStub:
            rolled_back = False

            def rollback(self):
                self.rolled_back = True

        db = SessionStub()
        body = CobrancaIn.model_validate(
            {"processoId": "p-a", "clienteId": "c-a", "valorCentavos": 1000}
        )

        with self.assertRaises(HTTPException) as error:
            criar_cobranca(
                body,
                db,
                {"role": "cliente", "tenant_id": "tenant-a", "sub": "client-user"},
            )

        self.assertEqual(error.exception.status_code, 403)
        self.assertTrue(db.rolled_back)


class ChargePayerEndpointTests(unittest.TestCase):
    def setUp(self):
        self.charge = SimpleNamespace(id="charge-a", tenant_id="tenant-a", status="pendente")
        self.db = Mock()
        self.db.query.return_value.filter_by.return_value.first.return_value = self.charge
        self.body = CriarClientePagadorIn.model_validate({
            "cobrancaId": "charge-a", "name": "Cliente Teste", "email": "cliente@example.com",
            "cpfCnpj": "123.456.789-01", "postalCode": "12345-678", "addressNumber": "42",
            "phone": "(11) 99999-0000",
        })
        self.auth = {"tenant_id": "tenant-a", "sub": "lawyer-a"}

    @patch("app.api.routes.cobrancas_routes.ASAAS_API_KEY", "test-token")
    @patch("app.api.routes.cobrancas_routes.httpx.post")
    @patch("app.api.routes.cobrancas_routes.httpx.get")
    def test_reuses_matching_asaas_payer_without_creating_duplicate(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"data": [
            {"id": "cus-existing", "cpfCnpj": "12345678901"}
        ]}

        result = criar_cliente_pagador(self.body, self.db, self.auth)

        self.assertEqual(result, {"customerId": "cus-existing"})
        post.assert_not_called()
        self.assertEqual(self.charge.status, "pendente")

    @patch("app.api.routes.cobrancas_routes.ASAAS_API_KEY", "test-token")
    @patch("app.api.routes.cobrancas_routes.httpx.post")
    @patch("app.api.routes.cobrancas_routes.httpx.get")
    def test_creates_payer_only_after_lookup_and_returns_provider_id(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"data": []}
        post.return_value.status_code = 201
        post.return_value.json.return_value = {"id": "cus-new"}

        result = criar_cliente_pagador(self.body, self.db, self.auth)

        self.assertEqual(result, {"customerId": "cus-new"})
        self.assertEqual(post.call_args.kwargs["json"]["cpfCnpj"], "12345678901")
        self.assertNotIn("tenant.asaas_customer_id", post.call_args.kwargs["json"])
        self.assertEqual(self.charge.status, "pendente")

    @patch("app.api.routes.cobrancas_routes.httpx.get")
    def test_rejects_foreign_charge_before_provider_access(self, get):
        self.db.query.return_value.filter_by.return_value.first.return_value = None

        with self.assertRaises(HTTPException) as error:
            criar_cliente_pagador(self.body, self.db, self.auth)

        self.assertEqual(error.exception.status_code, 404)
        get.assert_not_called()

    @patch("app.api.routes.cobrancas_routes.httpx.get")
    def test_rejects_closed_charge_before_provider_access(self, get):
        self.charge.status = "pago"

        with self.assertRaises(HTTPException) as error:
            criar_cliente_pagador(self.body, self.db, self.auth)

        self.assertEqual(error.exception.status_code, 400)
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
