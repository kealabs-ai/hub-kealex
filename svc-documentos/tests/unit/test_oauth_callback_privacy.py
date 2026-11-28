import os
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "oauth-callback-test-secret")

from app.api.routes.document_analysis_routes import google_drive_oauth_callback
from app.api.routes.google_drive_integration_routes import (
    _encode_state,
    complete_google_upload_oauth,
    google_callback,
)
from app.api.schemas.google_drive_oauth_schema import GoogleUploadOAuthCompletionIn
from starlette.responses import Response


class OAuthCallbackPrivacyTests(unittest.TestCase):
    def assert_no_store_headers(self, response):
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["pragma"], "no-cache")
        self.assertEqual(response.headers["referrer-policy"], "no-referrer")

    @patch.dict(os.environ, {"KEALEX_PUBLIC_APP_URL": "https://app.example.test"})
    def test_document_analysis_oauth_redirect_is_not_cached_or_referred(self):
        response = google_drive_oauth_callback(code="one-time-code", state="signed-state")

        self.assert_no_store_headers(response)
        query = parse_qs(urlsplit(response.headers["location"]).query)
        self.assertEqual(query["google_drive_oauth_code"], ["one-time-code"])
        self.assertEqual(query["google_drive_oauth_state"], ["signed-state"])

    @patch.dict(os.environ, {"KEALEX_PUBLIC_APP_URL": "https://app.example.test"})
    def test_upload_oauth_redirect_is_not_cached_or_referred(self):
        response = google_callback(code="one-time-code", state="signed-state")

        self.assert_no_store_headers(response)
        query = parse_qs(urlsplit(response.headers["location"]).query)
        self.assertEqual(query["google_drive_oauth_code"], ["one-time-code"])
        self.assertEqual(query["google_drive_oauth_state"], ["signed-state"])

    def test_secret_bearing_upload_oauth_completion_is_not_cached(self):
        payload = {"tenant_id": "tenant-a", "sub": "lawyer-a", "role": "advogado"}
        body = GoogleUploadOAuthCompletionIn(
            code="one-time-code", state=_encode_state(payload, "test-secret", purpose="upload"),
            client_id="oauth-client-id", client_secret="oauth-client-secret",
        )
        credentials = SimpleNamespace(refresh_token="oauth-refresh-token")

        class FakeFlow:
            @classmethod
            def from_client_config(cls, *_args, **_kwargs):
                return cls()

            def fetch_token(self, **_kwargs):
                return None

            @property
            def credentials(self):
                return credentials

        google_module = ModuleType("google_auth_oauthlib")
        flow_module = ModuleType("google_auth_oauthlib.flow")
        flow_module.Flow = FakeFlow
        google_module.flow = flow_module
        response = Response()
        with patch.dict(sys.modules, {
            "google_auth_oauthlib": google_module,
            "google_auth_oauthlib.flow": flow_module,
        }), patch.dict(os.environ, {
            "KEALEX_SECRET_KEY": "test-secret",
            "KEALEX_GOOGLE_OAUTH_REDIRECT_URI": "https://app.example.test/callback",
        }):
            result = complete_google_upload_oauth(body, None, response, payload)

        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["pragma"], "no-cache")
        self.assertEqual(response.headers["referrer-policy"], "no-referrer")
        self.assertEqual(result["refresh_token"], "oauth-refresh-token")


if __name__ == "__main__":
    unittest.main()
