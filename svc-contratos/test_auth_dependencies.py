import os
import unittest
from datetime import datetime, timedelta, timezone

os.environ["KEALEX_DATABASE_URL"] = "sqlite:///./unit_test.db"
os.environ["KEALEX_SECRET_KEY"] = "unit-test-secret"

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from app.api.dependencies import require_permission
from app.infrastructure.database.session import get_db


class ActiveTenantDatabase:
    def execute(self, _statement, _params):
        class Result:
            def mappings(self):
                return self

            def first(self):
                return {
                    "ativo": True,
                    "plano": "trial",
                    "trial_expires_at": datetime.utcnow() + timedelta(days=1),
                    "subscription_status": "active",
                    "subscription_expires_at": None,
                }
        return Result()


app = FastAPI()
app.dependency_overrides[get_db] = lambda: ActiveTenantDatabase()


@app.get("/contracts")
def list_contracts(payload=Depends(require_permission("contratos:read"))):
    return {"tenant_id": payload["tenant_id"]}


@app.get("/admin-only")
def admin_only(payload=Depends(require_permission("usuarios:write"))):
    return {"ok": True}


class AuthDependencyTests(unittest.TestCase):
    def token(self, exp, role="advogado"):
        return jwt.encode({"sub": "user-1", "tenant_id": "tenant-1", "role": role, "exp": exp}, "unit-test-secret", algorithm="HS256")

    def test_bearer_absent_invalid_and_expired_return_401(self):
        client = TestClient(app)
        self.assertEqual(client.get("/contracts").status_code, 401)
        self.assertEqual(client.get("/contracts", headers={"Authorization": "Bearer broken"}).status_code, 401)
        expired = self.token(datetime.now(timezone.utc) - timedelta(seconds=1))
        self.assertEqual(client.get("/contracts", headers={"Authorization": f"Bearer {expired}"}).status_code, 401)

    def test_valid_jwt_preserves_claim_tenant_and_permissions_return_403(self):
        client = TestClient(app)
        token = self.token(datetime.now(timezone.utc) + timedelta(minutes=5))
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/contracts", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tenant_id"], "tenant-1")
        self.assertEqual(client.get("/admin-only", headers=headers).status_code, 403)


if __name__ == "__main__":
    unittest.main()
