import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import HTTPException
from app.api.routes.office_routes import associar_por_codigo, create_escritorio
from app.api.schemas.office_schema import AssociarCodigoIn, EscritorioIn


def result_with(value):
    result = Mock()
    result.mappings.return_value.first.return_value = value
    return result


class OfficeTrialExpiryAuthorizationTests(unittest.TestCase):
    def test_trial_without_expiration_cannot_create_office(self):
        db = Mock()
        result = Mock()
        result.mappings.return_value.first.return_value = {"plano": "trial", "trial_expires_at": None}
        db.execute.return_value = result

        with self.assertRaises(HTTPException) as error:
            create_escritorio(
                EscritorioIn(nome="Office"), db,
                {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-1"},
            )

        self.assertEqual(error.exception.status_code, 403)
        self.assertIn("Trial expirado", error.exception.detail)
        db.add.assert_not_called()
        db.commit.assert_not_called()

class OfficeAssociationAuthorizationTests(unittest.TestCase):
    def test_association_rejects_foreign_tenant_office_code(self):
        db = Mock()
        db.execute.side_effect = [
            result_with({"id": "lawyer-1", "escritorio_id": None, "ativo": 1}),
            result_with(None),
        ]
        with self.assertRaises(HTTPException) as error:
            associar_por_codigo(
                AssociarCodigoIn(codigo="KX-FOREIGN"), db,
                {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-1"},
            )
        self.assertEqual(error.exception.status_code, 404)
        office_query, office_params = db.execute.call_args_list[1].args
        self.assertIn("tenant_id = :tid", str(office_query))
        self.assertEqual(office_params["tid"], "tenant-a")

    def test_office_lookup_and_capacity_count_use_same_tenant(self):
        db = Mock()
        user_result = result_with({"id": "lawyer-1", "escritorio_id": None, "ativo": 1})
        office_result = result_with({
            "id": "office-a", "tenant_id": "tenant-a", "nome": "Office A", "limite_advogados": 5
        })
        count_result = Mock()
        count_result.scalar_one.return_value = 0
        update_result = Mock(rowcount=1)
        db.execute.side_effect = [user_result, office_result, count_result, update_result]

        response = associar_por_codigo(
            AssociarCodigoIn(codigo="KX-LOCAL"), db,
            {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-1"},
        )
        self.assertEqual(response["escritorioId"], "office-a")
        office_query, office_params = db.execute.call_args_list[1].args
        count_query, count_params = db.execute.call_args_list[2].args
        self.assertIn("tenant_id = :tid", str(office_query))
        self.assertIn("tenant_id = :tid", str(count_query))
        self.assertEqual(office_params["tid"], "tenant-a")
        self.assertEqual(count_params["tid"], "tenant-a")
        db.commit.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()

