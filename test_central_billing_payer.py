import os
import re
import sys
import types
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch
import uuid

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-only"

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Cobranca
from app.api.schemas.schemas import CriarClientePagadorIn, PagamentoIn

legacy_context = types.ModuleType("app.legacy_context")
for name, value in {
    "ASAAS_BASE": "https://asaas.invalid/v3",
    "Cobranca": Cobranca,
    "Depends": __import__("fastapi").Depends,
    "HTTPException": HTTPException,
    "HistoricoCobranca": object,
    "KEALEX_ASAAS_API_KEY": "test-token",
    "PagamentoIn": PagamentoIn,
    "Session": Session,
    "_cobranca_to_dict": lambda row: row,
    "_digits": lambda value: re.sub(r"\D", "", value or ""),
    "datetime": datetime,
    "get_db": lambda: None,
    "uuid": uuid,
    "verify_token": lambda: {},
}.items():
    setattr(legacy_context, name, value)

previous_legacy_context = sys.modules.get("app.legacy_context")
previous_billing_routes = sys.modules.get("app.api.routes.billing_routes")
sys.modules["app.legacy_context"] = legacy_context
try:
    from app.api.routes.billing_routes import criar_cliente_pagador, _require_internal_billing_role
    billing_routes_module = sys.modules["app.api.routes.billing_routes"]
finally:
    imported_billing_routes = sys.modules.get("app.api.routes.billing_routes")
    if previous_billing_routes is None:
        sys.modules.pop("app.api.routes.billing_routes", None)
        routes_package = sys.modules.get("app.api.routes")
        if routes_package and getattr(routes_package, "billing_routes", None) is imported_billing_routes:
            delattr(routes_package, "billing_routes")
    else:
        sys.modules["app.api.routes.billing_routes"] = previous_billing_routes
    if previous_legacy_context is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_legacy_context


class CentralBillingAuthorizationTests(unittest.TestCase):
    def test_internal_roles_are_allowed_and_client_or_unknown_roles_are_denied(self):
        for role in ("admin", "escritorio", "advogado", "juridico"):
            with self.subTest(role=role):
                payload = {"role": role, "tenant_id": "tenant-a", "sub": "user-a"}
                self.assertIs(_require_internal_billing_role(payload), payload)
        for role in ("cliente", "unknown", None):
            with self.subTest(role=role):
                with self.assertRaises(HTTPException) as error:
                    _require_internal_billing_role({"role": role, "tenant_id": "tenant-a"})
                self.assertEqual(error.exception.status_code, 403)

    def test_every_central_billing_route_uses_the_internal_role_guard(self):
        from fastapi.routing import APIRoute

        routes = [route for route in billing_routes_module.router.routes if isinstance(route, APIRoute)]
        self.assertTrue(routes)
        for route in routes:
            with self.subTest(path=route.path, methods=route.methods):
                dependency_calls = {dependency.call for dependency in route.dependant.dependencies}
                self.assertIn(_require_internal_billing_role, dependency_calls)


class CentralBillingPayerTests(unittest.TestCase):
    def setUp(self):
        self.charge = SimpleNamespace(id="charge-a", tenant_id="tenant-a", status="pendente")
        self.db = Mock()
        self.db.query.return_value.filter_by.return_value.first.return_value = self.charge
        self.body = CriarClientePagadorIn.model_validate({
            "cobrancaId": "charge-a", "name": "Cliente Teste", "email": "cliente@example.com",
            "cpfCnpj": "123.456.789-01", "postalCode": "12345-678", "addressNumber": "42",
        })

    @patch.object(billing_routes_module, "KEALEX_ASAAS_API_KEY", "test-token")
    @patch.object(billing_routes_module.httpx, "post")
    @patch.object(billing_routes_module.httpx, "get")
    def test_reuses_existing_customer_without_writing_subscription_fields(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"data": [
            {"id": "cus-existing", "cpfCnpj": "12345678901"}
        ]}

        result = criar_cliente_pagador(self.body, self.db, {"tenant_id": "tenant-a"})

        self.assertEqual(result, {"customerId": "cus-existing"})
        post.assert_not_called()
        self.assertEqual(self.charge.status, "pendente")

    @patch.object(billing_routes_module, "KEALEX_ASAAS_API_KEY", "test-token")
    @patch.object(billing_routes_module.httpx, "post")
    @patch.object(billing_routes_module.httpx, "get")
    def test_creates_customer_after_lookup_miss(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"data": []}
        post.return_value.status_code = 201
        post.return_value.json.return_value = {"id": "cus-new"}

        result = criar_cliente_pagador(self.body, self.db, {"tenant_id": "tenant-a"})

        self.assertEqual(result, {"customerId": "cus-new"})
        self.assertEqual(post.call_args.kwargs["json"]["cpfCnpj"], "12345678901")
        self.assertEqual(self.charge.status, "pendente")

    @patch.object(billing_routes_module.httpx, "get")
    def test_rejects_out_of_scope_or_closed_charge_before_provider_access(self, get):
        for charge, expected_status in ((None, 404), (SimpleNamespace(status="cancelado"), 400)):
            self.db.query.return_value.filter_by.return_value.first.return_value = charge
            with self.subTest(expected_status=expected_status):
                with self.assertRaises(HTTPException) as error:
                    criar_cliente_pagador(self.body, self.db, {"tenant_id": "tenant-a"})
                self.assertEqual(error.exception.status_code, expected_status)
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
