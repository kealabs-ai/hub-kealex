import io
import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from fastapi import HTTPException

from app.api.routes import configuration_routes as routes


def _fake_response(payload: dict):
    response = MagicMock()
    response.read.return_value = json.dumps(payload).encode("utf-8")
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


class GoogleGeminiConfigTests(unittest.TestCase):
    def test_generate_request_sends_key_in_header_not_query(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["headers"] = {k.lower(): v for k, v in request.header_items()}
            return _fake_response({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

        with patch.object(routes.urllib.request, "urlopen", side_effect=fake_urlopen):
            answer = routes._provider_response("google", "test-key", "gemini-3.8-flash", "sys", [{"role": "user", "content": "oi"}], 10)

        self.assertEqual(answer, "ok")
        self.assertEqual(captured["url"], "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent")
        self.assertNotIn("key=", captured["url"])
        self.assertEqual(captured["headers"]["x-goog-api-key"], "test-key")

    def test_empty_candidates_do_not_crash(self):
        with patch.object(routes.urllib.request, "urlopen", return_value=_fake_response({"candidates": []})):
            self.assertEqual(routes._provider_response("google", "k", "gemini-3.8-flash", "s", [], 10), "")

    def test_stored_key_takes_precedence_over_env(self):
        with patch.dict("os.environ", {"KEALEX_GEMINI_API_KEY": "env-key"}):
            self.assertEqual(routes._google_api_key("stored-key"), "stored-key")
        with patch.dict("os.environ", {"KEALEX_GEMINI_API_KEY": "env-key"}):
            self.assertEqual(routes._google_api_key(None), "env-key")
        with patch.dict("os.environ", {"KEALEX_GEMINI_API_KEY": ""}):
            self.assertEqual(routes._google_api_key("  stored-key  "), "stored-key")

    def test_missing_key_is_rejected(self):
        with patch.dict("os.environ", {"KEALEX_GEMINI_API_KEY": ""}):
            with self.assertRaises(HTTPException) as raised:
                routes._google_api_key(None)
        self.assertEqual(raised.exception.status_code, 400)

    def test_validation_failure_does_not_leak_provider_body(self):
        secret_body = b"CPF=52998224725 key=AIza-secret"
        error = HTTPError("https://generativelanguage.googleapis.com", 400, "bad request", {}, io.BytesIO(secret_body))
        with patch.object(routes.urllib.request, "urlopen", side_effect=error):
            with self.assertRaises(HTTPException) as raised:
                routes._google_validate_model("test-key", "gemini-invalid")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertNotIn("52998224725", str(raised.exception.detail))
        self.assertNotIn("AIza-secret", str(raised.exception.detail))

    def test_list_models_keeps_only_chat_models(self):
        payload = {"models": [
            {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-embedding-001", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/gemini-3.5-flash-image", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-3.5-flash-lite", "baseModelId": "gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-bison", "supportedGenerationMethods": ["generateContent"]},
        ]}
        with patch.object(routes.urllib.request, "urlopen", return_value=_fake_response(payload)):
            self.assertEqual(routes._google_list_models("k"), ["gemini-3.5-flash-lite", "gemini-3.8-flash"])



class GoogleModelosEndpointTests(unittest.TestCase):
    def test_typed_key_is_used_for_test_and_not_saved(self):
        row = MagicMock()
        row.api_key = "saved-key"
        db = MagicMock()
        db.get.return_value = row
        with patch.object(routes, "_google_list_models", return_value=["gemini-3.8-flash"]) as listed:
            result = routes._google_models_response(db, "tenant-1", "typed-key")
        listed.assert_called_once_with("typed-key")
        self.assertEqual(result, {"provider": "google", "models": ["gemini-3.8-flash"]})
        self.assertFalse(db.add.called)
        self.assertFalse(db.commit.called)

    def test_without_typed_key_uses_saved_key(self):
        row = MagicMock()
        row.api_key = "saved-key"
        db = MagicMock()
        db.get.return_value = row
        with patch.object(routes, "_google_list_models", return_value=["gemini-3.8-flash"]) as listed:
            routes._google_models_response(db, "tenant-1", "   ")
        listed.assert_called_once_with("saved-key")


if __name__ == "__main__":
    unittest.main()
