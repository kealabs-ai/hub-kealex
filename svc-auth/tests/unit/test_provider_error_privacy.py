import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")

from fastapi import HTTPException
from app.api.routes.billing_routes import assinar_pix, criar_cliente_asaas
from app.api.schemas.billing_schema import AssinarPixIn, HolderInfoIn


class AsaasProviderErrorPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.tenant = SimpleNamespace(
            id="tenant-1",
            asaas_customer_id="customer-1",
            asaas_checkout_id=None,
            asaas_subscription_id=None,
            subscription_status=None,
            subscription_plan=None,
            subscription_cycle=None,
            plano="trial",
            trial_expires_at=datetime.utcnow() + timedelta(days=7),
            ativo=True,
            next_due_date=None,
        )
        self.db = Mock()
        self.db.query.return_value.filter_by.return_value.first.return_value = self.tenant
        self.payload = {"tenant_id": self.tenant.id, "sub": "user-1", "role": "admin"}
        self.provider_body = "CPF=52998224725 access_token=asaas-secret"

    def provider_error(self, status=400, json_body=None):
        response = Mock(status_code=status, text=self.provider_body)
        if json_body is None:
            response.json.side_effect = ValueError("provider returned non-JSON error")
        else:
            response.json.return_value = json_body
        return response

    def assert_safe_provider_error(self, action, expected_message):
        with self.assertRaises(HTTPException) as error:
            action()
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(error.exception.detail, expected_message)
        self.assertNotIn("52998224725", str(error.exception.detail))
        self.assertNotIn("asaas-secret", str(error.exception.detail))

    @patch("app.api.routes.billing_routes.httpx.post")
    def test_customer_error_does_not_parse_or_return_provider_body(self, post):
        self.tenant.asaas_customer_id = None
        response = self.provider_error()
        post.return_value = response
        body = HolderInfoIn(
            name="Example User", email="user@example.com", cpfCnpj="52998224725",
            postalCode="01001000", addressNumber="10",
        )

        self.assert_safe_provider_error(
            lambda: criar_cliente_asaas(body, self.db, self.payload),
            "Asaas recusou os dados do titular. Confira e tente novamente.",
        )
        response.json.assert_not_called()

    @patch("app.api.routes.billing_routes.httpx.post")
    def test_pix_subscription_error_does_not_parse_or_return_provider_body(self, post):
        response = self.provider_error(json_body={"errors": [self.provider_body]})
        post.return_value = response
        body = AssinarPixIn(plano="starter", asaasCustomerId="customer-1")

        self.assert_safe_provider_error(
            lambda: assinar_pix(body, self.db, self.payload),
            "Asaas nao conseguiu criar a assinatura PIX.",
        )
        response.json.assert_not_called()

    @patch("app.api.routes.billing_routes.httpx.get")
    @patch("app.api.routes.billing_routes.httpx.post")
    def test_pix_qr_error_does_not_return_provider_body(self, post, get):
        subscription = Mock(status_code=201)
        subscription.json.return_value = {"id": "subscription-1"}
        payment_list = Mock(status_code=200)
        payment_list.json.return_value = {"data": [{"id": "payment-1", "dueDate": "2026-12-01"}]}
        qr_error = self.provider_error()
        post.return_value = subscription
        get.side_effect = [payment_list, qr_error]
        body = AssinarPixIn(plano="starter", asaasCustomerId="customer-1")

        self.assert_safe_provider_error(
            lambda: assinar_pix(body, self.db, self.payload),
            "Nao foi possivel obter o QR Code PIX no Asaas.",
        )
        qr_error.json.assert_not_called()

    @patch("app.api.routes.billing_routes.httpx.get")
    def test_overdue_pix_qr_error_does_not_return_provider_body(self, get):
        self.tenant.subscription_status = "past_due"
        self.tenant.asaas_subscription_id = "subscription-1"
        self.tenant.subscription_plan = "starter"
        payments = Mock(status_code=200)
        payments.json.return_value = {"data": [{
            "id": "payment-1", "status": "OVERDUE", "billingType": "PIX",
            "dueDate": "2026-12-01", "value": 197.0,
        }]}
        qr_error = self.provider_error()
        get.side_effect = [payments, qr_error]
        body = AssinarPixIn(plano="starter", asaasCustomerId="customer-1")

        self.assert_safe_provider_error(
            lambda: assinar_pix(body, self.db, self.payload),
            "Nao foi possivel recuperar o QR Code PIX no Asaas.",
        )
        qr_error.json.assert_not_called()


if __name__ == "__main__":
    unittest.main()
