import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.atendimento_routes import router
from app.api.schemas.atendimento_schema import AtendimentoCreateIn
from app.infrastructure.database.models import Atendimento
from app.infrastructure.database.session import get_db
from app.infrastructure.security.auth import verify_token


ADVOGADO = {"sub": "user-1", "tenant_id": "tenant-a", "role": "advogado"}
OUTRO_ADVOGADO = {"sub": "user-2", "tenant_id": "tenant-a", "role": "advogado"}
ESCRITORIO = {"sub": "user-3", "tenant_id": "tenant-a", "role": "escritorio"}

VALIDO = {
    "nome": "Maria Silva",
    "telefone": "(11) 99999-1234",
    "horario": "2026-12-28T10:00:00Z",
    "descricao": "Cliente pediu andamento do processo trabalhista.",
}


class AtendimentoSchemaTests(unittest.TestCase):
    def test_accepts_formatted_phone_and_strips_text(self):
        body = AtendimentoCreateIn.model_validate({**VALIDO, "nome": "  Maria Silva  "})
        self.assertEqual(body.telefone, "11999991234")
        self.assertEqual(body.nome, "Maria Silva")

    def test_rejects_phone_with_wrong_digit_count(self):
        with self.assertRaises(ValidationError):
            AtendimentoCreateIn.model_validate({**VALIDO, "telefone": "1199999"})

    def test_rejects_horario_without_timezone(self):
        with self.assertRaises(ValidationError):
            AtendimentoCreateIn.model_validate({**VALIDO, "horario": "2026-12-28T10:00:00"})

    def test_rejects_blank_description(self):
        with self.assertRaises(ValidationError):
            AtendimentoCreateIn.model_validate({**VALIDO, "descricao": "      "})


class AtendimentoRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        )
        Atendimento.__table__.create(bind=self.engine)
        Session = sessionmaker(bind=self.engine)

        self.current = dict(ADVOGADO)
        app = FastAPI()
        app.include_router(router)

        def override_db():
            db = Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[verify_token] = lambda: dict(self.current)
        self.app = app
        self.client = TestClient(app)

    def tearDown(self):
        self.engine.dispose()

    def test_create_and_list_returns_normalized_record(self):
        response = self.client.post("/v1/lex/atendimentos", json=VALIDO)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["telefone"], "11999991234")
        self.assertEqual(body["horario"], "2026-12-28T10:00:00Z")
        self.assertTrue(body["criadoEm"].endswith("Z"))

        listed = self.client.get("/k1/lex/atendimentos").json()
        self.assertEqual([item["id"] for item in listed], [body["id"]])

    def test_horario_with_offset_is_stored_in_utc(self):
        response = self.client.post(
            "/v1/lex/atendimentos", json={**VALIDO, "horario": "2026-12-28T10:00:00-03:00"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["horario"], "2026-12-28T13:00:00Z")

    def test_list_is_scoped_to_the_owner(self):
        self.client.post("/v1/lex/atendimentos", json=VALIDO)

        self.current = dict(OUTRO_ADVOGADO)
        self.assertEqual(self.client.get("/v1/lex/atendimentos").json(), [])

    def test_non_advogado_staff_roles_are_forbidden(self):
        self.current = dict(ESCRITORIO)
        self.assertEqual(self.client.get("/v1/lex/atendimentos").status_code, 403)
        self.assertEqual(self.client.post("/v1/lex/atendimentos", json=VALIDO).status_code, 403)

    def test_missing_bearer_is_rejected_by_shared_auth(self):
        self.app.dependency_overrides.pop(verify_token)
        self.assertEqual(self.client.get("/v1/lex/atendimentos").status_code, 401)

    def test_invalid_payload_returns_422(self):
        response = self.client.post("/v1/lex/atendimentos", json={**VALIDO, "horario": "2026-12-28T10:00:00"})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
