import os
import sys
import types
import unittest

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.infrastructure.database.models import AgenteIA, Base

legacy_context = types.ModuleType("app.legacy_context")
legacy_context.AgenteIA = AgenteIA
legacy_context.AgenteIACreate = type("AgenteIACreate", (BaseModel,), {})
legacy_context.AgenteIAUpdate = type("AgenteIAUpdate", (BaseModel,), {})
legacy_context.Depends = Depends
legacy_context.HTTPException = HTTPException
legacy_context.Session = Session
legacy_context._require_admin = lambda: None
legacy_context._row = lambda row: {column.name: getattr(row, column.name) for column in row.__table__.columns}
legacy_context._validate_model_provider = lambda *_: None
legacy_context.datetime = __import__("datetime").datetime
legacy_context.get_db = lambda: None
legacy_context.verify_token = lambda: {}
previous_legacy = sys.modules.get("app.legacy_context")
previous_routes = sys.modules.get("app.api.routes.agent_routes")
sys.modules["app.legacy_context"] = legacy_context
try:
    from app.api.routes.agent_routes import buscar_agente, buscar_agente_by_id, listar_agentes
finally:
    imported_routes = sys.modules.get("app.api.routes.agent_routes")
    if previous_routes is None:
        sys.modules.pop("app.api.routes.agent_routes", None)
        routes_package = sys.modules.get("app.api.routes")
        if routes_package and getattr(routes_package, "agent_routes", None) is imported_routes:
            delattr(routes_package, "agent_routes")
    else:
        sys.modules["app.api.routes.agent_routes"] = previous_routes
    if previous_legacy is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_legacy


class AgentSecretAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[AgenteIA.__table__])
        self.db = Session(self.engine)
        self.db.add_all([
            AgenteIA(id="public", tenant_id="tenant", nome="Public", provider="provider",
                     api_key="secret-key", modelo="model", publico=True, ativo=True),
            AgenteIA(id="private", tenant_id="tenant", nome="Private", provider="provider",
                     api_key="private-key", modelo="model", publico=False, ativo=True),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_public_agent_detail_never_returns_provider_secret(self):
        for response in (
            buscar_agente_by_id("public", db=self.db, payload={"tenant_id": "tenant", "role": "advogado"}),
            buscar_agente({"id": "public"}, db=self.db, payload={"tenant_id": "tenant", "role": "advogado"}),
        ):
            self.assertNotIn("api_key", response)
            self.assertTrue(response["configured"])

    def test_admin_agent_listing_never_returns_provider_secret(self):
        response = listar_agentes(db=self.db, payload={"tenant_id": "tenant"})
        self.assertEqual(len(response), 2)
        for agent in response:
            self.assertNotIn("api_key", agent)
            self.assertTrue(agent["configured"])

    def test_private_agent_remains_hidden_from_non_admin(self):
        with self.assertRaises(HTTPException) as error:
            buscar_agente_by_id("private", db=self.db, payload={"tenant_id": "tenant", "role": "advogado"})
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
