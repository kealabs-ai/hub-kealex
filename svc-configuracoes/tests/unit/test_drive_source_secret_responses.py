import os
import unittest
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.drive_routes import (
    DriveSourceCreate,
    DriveSourceUpdate,
    atualizar_drive_source,
    criar_drive_source,
    listar_drive_sources,
)
from app.infrastructure.database.models.configuration_model import Base, DriveSource


class DriveSourceSecretResponseTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[DriveSource.__table__])
        self.db = Session(self.engine)
        self.payload = {"tenant_id": "tenant-test", "role": "admin", "sub": "user-test"}
        self.secret = '{"type":"service_account","private_key":"drive-unit-private-key"}'

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def assert_redacted(self, response):
        self.assertNotIn("service_account", response)
        self.assertNotIn("drive-unit-private-key", str(response))
        self.assertTrue(response["service_account_configured"])

    def test_create_list_and_update_never_return_service_account_secret(self):
        with patch("app.api.routes.drive_routes._get_drive_service", return_value=object()):
            created = criar_drive_source(
                DriveSourceCreate(pasta_id="folder-test", nome_pasta="Pasta de teste", service_account=self.secret),
                db=self.db,
                payload=self.payload,
            )

        self.assert_redacted(created)
        stored = self.db.query(DriveSource).filter_by(id=created["id"]).one()
        self.assertEqual(stored.service_account, self.secret)

        listed = listar_drive_sources(db=self.db, payload=self.payload)
        self.assertEqual(len(listed), 1)
        self.assert_redacted(listed[0])

        updated = atualizar_drive_source(
            created["id"], DriveSourceUpdate(nome_pasta="Pasta atualizada"), db=self.db, payload=self.payload
        )
        self.assert_redacted(updated)
        self.assertEqual(updated["nome_pasta"], "Pasta atualizada")
        self.assertEqual(stored.service_account, self.secret)


if __name__ == "__main__":
    unittest.main()
