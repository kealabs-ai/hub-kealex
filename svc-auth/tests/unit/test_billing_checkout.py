import os
import sys
import unittest
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")

from app.application.use_cases.asaas_checkout import build_asaas_checkout_payload
from app.api.schemas.billing_schema import AssinarIn
from pydantic import ValidationError


class HostedSubscriptionCheckoutTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"value": 197.0, "description": "Plano Starter"}

    def test_monthly_checkout_never_contains_cardholder_data(self):
        payload = build_asaas_checkout_payload("tenant-1", "cus-1", "mensal", self.plan, "https://app.example", "2026-11-27")
        self.assertEqual(payload["billingTypes"], ["CREDIT_CARD"])
        self.assertEqual(payload["chargeTypes"], ["RECURRENT"])
        self.assertEqual(payload["subscription"]["cycle"], "MONTHLY")
        self.assertEqual(payload["items"][0]["value"], 197.0)
        self.assertEqual(payload["externalReference"], "tenant-1")
        self.assertNotIn("creditCard", payload)
        self.assertNotIn("creditCardHolderInfo", payload)
        self.assertNotIn("remoteIp", payload)

    def test_quarterly_checkout_preserves_three_month_discount(self):
        payload = build_asaas_checkout_payload("tenant-1", "cus-1", "trimestral", self.plan, "https://app.example", "2026-11-27")
        self.assertEqual(payload["subscription"]["cycle"], "QUARTERLY")
        self.assertEqual(payload["items"][0]["value"], 561.45)

    def test_subscription_api_schema_rejects_card_fields(self):
        with self.assertRaises(ValidationError):
            AssinarIn.model_validate({
                "plano": "starter", "asaasCustomerId": "cus-1",
                "creditCard": {"number": "4111111111111111"}, "remoteIp": "127.0.0.1",
            })

if __name__ == "__main__":
    unittest.main()
