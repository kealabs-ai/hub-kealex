import os
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from app.application.use_cases.certificates import _apply_cnd_result, create_request, serialize_request


class CertificateMessagePrivacyTests(unittest.TestCase):
    def make_request(self):
        return SimpleNamespace(
            id="request-1", tenant_id="tenant-1", user_id="user-1", provider="receita-federal",
            certificate_type="Certidao", subject_type="CPF", subject_identifier_masked="***.***.123-**",
            status="PENDING", external_protocol=None, error_code=None, result_message=None,
            result_key=None, created_at=datetime(2026, 1, 1), updated_at=None, completed_at=None,
            document=None, portal_url="https://gov.br",
        )

    @patch("app.application.use_cases.certificates.confirm_service_credits")
    def test_provider_message_is_not_persisted_or_returned(self, _confirm):
        request = self.make_request()
        provider_message = "CPF 12345678901; access_token=provider-secret"

        _apply_cnd_result(Mock(), request, {"Status": 3, "Mensagem": provider_message}, "user-1")
        response = serialize_request(request)

        self.assertEqual(request.result_message, "A Receita Federal nao emitiu a certidao para os dados informados.")
        self.assertNotIn("12345678901", response["message"])
        self.assertNotIn("provider-secret", response["message"])

    @patch("app.application.use_cases.certificates.confirm_service_credits")
    def test_processing_message_does_not_expose_provider_text(self, _confirm):
        request = self.make_request()

        response = _apply_cnd_result(
            Mock(), request, {"Status": 7, "Chave": "continuation-key", "Mensagem": "CPF 12345678901"}, "user-1"
        )

        self.assertEqual(request.result_message, "A consulta continua em processamento.")
        self.assertEqual(response["consultaKey"], "continuation-key")
        self.assertNotIn("12345678901", serialize_request(request)["message"])

    @patch("app.application.use_cases.certificates.confirm_service_credits")
    def test_invalid_provider_continuation_key_is_not_returned(self, _confirm):
        request = self.make_request()
        oversized_key = "sensitive-key-" + "x" * 250

        response = _apply_cnd_result(
            Mock(), request, {"Status": 7, "Chave": oversized_key, "Mensagem": "processing"}, "user-1"
        )

        self.assertEqual(response["status"], "FAILED")
        self.assertIsNone(response["consultaKey"])
        self.assertNotIn(oversized_key, str(response))

    @patch("app.application.use_cases.certificates._mode", return_value="OFFICIAL_API")
    @patch("app.application.use_cases.certificates._consultar_cnd", side_effect=RuntimeError("CPF 52998224725 token=provider-secret"))
    @patch("app.application.use_cases.certificates.reserve_service_credits")
    @patch("app.application.use_cases.certificates.refund_service_credits")
    def test_integration_exception_is_not_persisted_or_returned(self, _refund, _reserve, _consult, _mode):
        response = create_request(
            Mock(), {"tenant_id": "tenant-1", "sub": "user-1"},
            "receita-federal", {"document": "529.982.247-25"},
        )

        self.assertEqual(response["message"], "Nao foi possivel concluir a consulta a Receita Federal. Tente novamente mais tarde.")
        self.assertNotIn("52998224725", response["message"])
        self.assertNotIn("provider-secret", response["message"])
        _consult.assert_called_once()


if __name__ == "__main__":
    unittest.main()
