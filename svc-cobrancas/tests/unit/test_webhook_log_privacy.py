import ast
import asyncio
import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from starlette.requests import Request

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from app.api.routes import cobrancas_routes

ROOT = Path(__file__).resolve().parents[3]
WEBHOOK_SOURCES = (
    (ROOT / "app/api/routes/auth_routes.py", "asaas_webhook"),
    (ROOT / "svc-cobrancas/app/api/routes/cobrancas_routes.py", "webhook_asaas"),
)
SENSITIVE_LOG_NAMES = {"event_id", "subscription_id", "tenant_ref", "external_ref", "payment", "event"}


class WebhookLogPrivacyTests(unittest.TestCase):
    def test_webhook_log_calls_do_not_include_external_or_tenant_identifiers(self):
        for path, function_name in WEBHOOK_SOURCES:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            function = next(
                node for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name
            )
            calls = [
                node for node in ast.walk(function)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"debug", "info", "warning", "error"}
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in {"logging", "logger"}
            ]
            with self.subTest(source=path.name):
                for call in calls:
                    dynamic_args = call.args[1:]
                    names = {child.id for arg in dynamic_args for child in ast.walk(arg) if isinstance(child, ast.Name)}
                    self.assertTrue(names.isdisjoint(SENSITIVE_LOG_NAMES), f"sensitive log argument in {path}:{call.lineno}")
                    self.assertFalse(
                        any(
                            isinstance(child, ast.Attribute)
                            and child.attr == "id"
                            and isinstance(child.value, ast.Name)
                            and child.value.id in {"tenant", "cobranca"}
                            for arg in dynamic_args for child in ast.walk(arg)
                        ),
                        f"tenant/charge ID logged in {path}:{call.lineno}",
                    )

    def test_duplicate_provider_event_log_omits_event_id_at_runtime(self):
        event_id = "evt-private-log-sentinel"
        body = json.dumps({"id": event_id, "event": "PAYMENT_RECEIVED"}).encode()
        sent = False

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.request", "body": b"", "more_body": False}

        request = Request({
            "type": "http", "method": "POST", "scheme": "http", "path": "/v1/lex/cobrancas/webhook",
            "raw_path": b"/v1/lex/cobrancas/webhook", "query_string": b"", "headers": [],
            "server": ("testserver", 80), "client": ("testclient", 1234), "http_version": "1.1",
        }, receive)
        db = Mock()
        db.get.return_value = object()
        with patch.object(cobrancas_routes, "_verify_webhook_token", return_value=True):
            with self.assertLogs(level="INFO") as captured:
                result = asyncio.run(cobrancas_routes.webhook_asaas(request, db))

        self.assertEqual(result, {"ok": True, "duplicated": True})
        self.assertNotIn(event_id, "\n".join(captured.output))


if __name__ == "__main__":
    unittest.main()
