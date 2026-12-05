import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://unit:unit@127.0.0.1/unit_test"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-secret"

from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.exc import OperationalError

from app.infrastructure.database.models import CalculationMemory
from app.infrastructure.database.session import get_db
from app.main import app


class CalculationListRouteTests(unittest.TestCase):
    def setUp(self):
        self.actor = {"tenant_id": "tenant-a", "sub": "user-a", "role": "advogado"}
        self.query = Mock()
        self.query.filter_by.return_value = self.query
        self.query.order_by.return_value = self.query
        self.query.limit.return_value = self.query
        self.query.all.return_value = []
        self.db = Mock()
        self.db.query.return_value = self.query
        self.db.execute.return_value.mappings.return_value.first.return_value = {
            "ativo": True,
            "plano": "trial",
            "trial_expires_at": datetime.utcnow() + timedelta(days=1),
            "subscription_status": "active",
            "subscription_expires_at": None,
        }
        app.dependency_overrides[get_db] = lambda: self.db

    def auth_headers(self):
        token = jwt.encode(
            {
                **self.actor,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            "unit-test-secret",
            algorithm="HS256",
        )
        return {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_list_calculations_returns_empty_list_scoped_to_jwt_tenant(self):
        with TestClient(app) as client:
            response = client.get("/v1/lex/calculadoras/calculos", headers=self.auth_headers())

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), [])
        self.db.query.assert_called_once_with(CalculationMemory)
        self.query.filter_by.assert_called_once_with(tenant_id="tenant-a")

    def test_database_failure_returns_generic_503_without_driver_details(self):
        self.query.all.side_effect = OperationalError(
            "SELECT", {}, Exception("private database connection detail")
        )

        with TestClient(app) as client:
            response = client.get("/v1/lex/calculadoras/calculos", headers=self.auth_headers())

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Banco de dados temporariamente indisponível"})
        self.assertNotIn("private database connection detail", response.text)


if __name__ == "__main__":
    unittest.main()
