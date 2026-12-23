import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from app.application.use_cases.user_api_keys import _user_api_key_json


class UserApiKeyMaskTests(unittest.TestCase):
    def _row(self, secret: str):
        return SimpleNamespace(
            id="key-1", tipo="modelo", provider="openai", model="gpt-5.5",
            api_key_encrypted="ignored", is_active=True, created_at=None, updated_at=None,
        )

    def test_masked_key_uses_real_bullet_and_last_four_characters(self):
        secret = "sk-abcdef1234"
        with patch("app.application.use_cases.user_api_keys._decrypt_user_api_key", return_value=secret):
            masked = _user_api_key_json(self._row(secret))["api_key_masked"]
        self.assertEqual(masked, "•" * 9 + "1234")
        self.assertTrue(all(ch == "•" or ch.isascii() for ch in masked))
        self.assertNotIn("â€", masked)  # sem mojibake de "•"
        self.assertNotIn("Â", masked)

    def test_masked_key_bullets_are_utf8_encoded_once(self):
        secret = "sk-abcdef1234"
        with patch("app.application.use_cases.user_api_keys._decrypt_user_api_key", return_value=secret):
            masked = _user_api_key_json(self._row(secret))["api_key_masked"]
        self.assertEqual(masked.encode("utf-8")[:3], b"\xe2\x80\xa2")


if __name__ == "__main__":
    unittest.main()
