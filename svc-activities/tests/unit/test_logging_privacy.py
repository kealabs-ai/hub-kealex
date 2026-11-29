import asyncio
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
_TEST_DB_DIR = tempfile.TemporaryDirectory(prefix="kealex-activities-db-")
_TEST_DB_PATH = (Path(_TEST_DB_DIR.name) / "activities.sqlite").as_posix()
os.environ["KEALEX_DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")

from app.main import initialize_database
from app.core.middleware import ActivityConsoleLogMiddleware
from app.infrastructure.database.session import engine


class ActivityLoggingPrivacyTests(unittest.TestCase):
    def test_middleware_does_not_log_request_or_response_content(self):
        request_body = b"private-request-content"
        response_body = b"private-response-content"
        sensitive_path_identifier = "0001234-12.2026.8.26.0001"
        scope = {
            "type": "http",
            "method": "POST",
            "path": f"/k1/lex/activities/{sensitive_path_identifier}",
            "query_string": b"secret=query-value",
        }
        sent = []

        async def receive():
            return {"type": "http.request", "body": request_body, "more_body": False}

        async def send(message):
            sent.append(message)

        async def application(_scope, _receive, send_message):
            await _receive()
            await send_message({"type": "http.response.start", "status": 200, "headers": []})
            await send_message({"type": "http.response.body", "body": response_body})

        middleware = ActivityConsoleLogMiddleware(application)
        output = StringIO()
        with redirect_stdout(output):
            asyncio.run(middleware(scope, receive, send))

        log_text = output.getvalue()
        self.assertNotIn(request_body.decode(), log_text)
        self.assertNotIn(response_body.decode(), log_text)
        self.assertNotIn("secret=query-value", log_text)
        self.assertNotIn(sensitive_path_identifier, log_text)
        self.assertIn("/k1/lex/activities", log_text)
        self.assertIn("status=200", log_text)
        self.assertEqual(sent[0]["status"], 200)

    def test_database_error_logs_type_without_exception_message(self):
        output = StringIO()
        sensitive_message = "password=must-not-be-logged"

        with patch(
            "app.main.Base.metadata.create_all",
            side_effect=RuntimeError(sensitive_message),
        ):
            with redirect_stdout(output):
                initialize_database()

        log_line = output.getvalue()
        self.assertIn("RuntimeError", log_line)
        self.assertNotIn(sensitive_message, log_line)


def tearDownModule():
    engine.dispose()
    _TEST_DB_DIR.cleanup()


if __name__ == "__main__":
    unittest.main()

