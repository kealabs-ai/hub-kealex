import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException

from app.application.use_cases.ai_providers import _openai_response, _provider_response


class AiProviderErrorPrivacyTests(unittest.TestCase):
    def test_openai_error_body_is_not_returned(self):
        secret_body = b"CPF=52998224725 document=confidential-petition"
        error = HTTPError("https://api.openai.com/v1/responses", 400, "bad request", {}, io.BytesIO(secret_body))
        with patch("app.application.use_cases.ai_providers.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(HTTPException) as raised:
                _openai_response("test-key", "gpt-test", "system secret", [], 100, None)

        self.assertEqual(raised.exception.status_code, 502)
        self.assertNotIn("52998224725", str(raised.exception.detail))
        self.assertNotIn("confidential-petition", str(raised.exception.detail))

    def test_other_provider_error_body_is_not_returned(self):
        secret_body = b"CPF=52998224725 document=confidential-petition"
        error = HTTPError("https://api.anthropic.com/v1/messages", 400, "bad request", {}, io.BytesIO(secret_body))
        with patch("app.application.use_cases.ai_providers.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(HTTPException) as raised:
                _provider_response("claude", "test-key", "claude-test", "system secret", [], 100)

        self.assertEqual(raised.exception.status_code, 502)
        self.assertNotIn("52998224725", str(raised.exception.detail))
        self.assertNotIn("confidential-petition", str(raised.exception.detail))
