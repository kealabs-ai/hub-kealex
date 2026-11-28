import os
import unittest

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.agent_routes import (
    AgenteIACreate,
    AgenteIAUpdate,
    buscar_agente,
    criar_agente,
    listar_agentes,
    atualizar_agente,
)
from app.api.routes.configuration_routes import (
    CdnIn,
    DatabaseIn,
    IaIn,
    get_cdn,
    get_database,
    get_database_env,
    save_cdn,
    save_database,
    save_ia,
)
from app.infrastructure.database.models.configuration_model import AgenteIA, CfgCdn, CfgDatabase, CfgIa, Base


class AgentSecretResponseTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[AgenteIA.__table__, CfgCdn.__table__, CfgDatabase.__table__, CfgIa.__table__])
        self.db = Session(self.engine)
        self.payload = {"tenant_id": "tenant-test", "escritorio_id": None, "role": "admin", "sub": "user-test"}

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def assert_secret_redacted(self, response):
        self.assertNotIn("api_key", response)
        self.assertTrue(response["configured"])

    def test_list_detail_create_and_update_never_return_agent_secret(self):
        created = criar_agente(
            AgenteIACreate(
                nome="Agente isolado",
                provider="groq",
                api_key="gsk-unit-test-secret",
                modelo="llama-3.3-70b-versatile",
            ),
            db=self.db,
            payload=self.payload,
        )
        self.assert_secret_redacted(created)

        listed = listar_agentes(db=self.db, payload=self.payload)
        self.assertEqual(len(listed), 1)
        self.assert_secret_redacted(listed[0])

        detail = buscar_agente(created["id"], db=self.db, payload=self.payload)
        self.assert_secret_redacted(detail)

        updated = atualizar_agente(
            created["id"], AgenteIAUpdate(nome="Agente atualizado"), db=self.db, payload=self.payload
        )
        self.assert_secret_redacted(updated)
        self.assertEqual(updated["nome"], "Agente atualizado")

    def test_saving_provider_config_never_returns_api_key(self):
        response = save_ia(
            IaIn(provider="groq", api_key="gsk-unit-test-config-secret", modelo="llama-3.3-70b-versatile"),
            db=self.db,
            payload=self.payload,
        )
        self.assertNotIn("api_key", response)
        self.assertTrue(response["configured"])

    def test_cdn_and_database_credentials_are_redacted_and_preserved_when_blank(self):
        cdn = save_cdn(
            CdnIn(access_key_id="access-unit-secret", secret_access_key="cdn-unit-secret"),
            db=self.db,
            payload=self.payload,
        )
        self.assertNotIn("access_key_id", cdn)
        self.assertNotIn("secret_access_key", cdn)
        self.assertTrue(cdn["access_key_id_configured"])
        self.assertTrue(cdn["secret_access_key_configured"])

        cdn = save_cdn(CdnIn(secret_access_key=""), db=self.db, payload=self.payload)
        self.assertTrue(cdn["secret_access_key_configured"])
        stored_cdn = get_cdn(db=self.db, payload=self.payload)
        self.assertNotIn("secret_access_key", stored_cdn)

        database = save_database(
            DatabaseIn(connection_string="mysql://user:db-unit-secret@localhost/isolated"),
            db=self.db,
            payload=self.payload,
        )
        self.assertNotIn("connection_string", database)
        self.assertTrue(database["connection_string_configured"])
        database = save_database(DatabaseIn(connection_string=""), db=self.db, payload=self.payload)
        self.assertTrue(database["connection_string_configured"])
        self.assertNotIn("connection_string", get_database(db=self.db, payload=self.payload))

    def test_environment_database_endpoint_never_returns_credentials(self):
        from unittest.mock import patch
        from app.api.routes import configuration_routes

        with patch.object(configuration_routes, "KEALEX_DATABASE_URL", "mysql+pymysql://unit-user:env-unit-secret@127.0.0.1:3306/unit_db"):
            response = get_database_env(payload=self.payload)

        self.assertEqual(response["host"], "127.0.0.1")
        self.assertTrue(response["configured"])
        for field in ("user", "password", "connection_string"):
            self.assertNotIn(field, response)
        self.assertNotIn("env-unit-secret", str(response))


if __name__ == "__main__":
    unittest.main()
