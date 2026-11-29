import sys
import types
import unittest
from datetime import datetime
from types import SimpleNamespace

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

legacy_context = types.ModuleType("app.legacy_context")
for name in (
    "AIPlanPolicy", "AIUserPolicy", "AgenteIA", "CfgIa", "CfgIaProvider", "UserApiKey",
):
    setattr(legacy_context, name, type(name, (), {}))
for name in ("AIPlanPolicyIn", "AIUserPolicyIn", "IaChatIn", "IaIn", "IaProviderIn"):
    setattr(legacy_context, name, type(name, (BaseModel,), {}))
legacy_context.AI_DEFAULT_MENUS = []
legacy_context.AI_DEFAULT_PLANS = []
legacy_context.Depends = Depends
legacy_context.HTTPException = HTTPException
legacy_context.IA_DEFAULT_MODELS = {}
legacy_context.MODELOS_DISPONIVEIS = {}
legacy_context.Session = Session
legacy_context._ai_json_items = lambda *args: []
legacy_context._current_api_key_owner = lambda *args: ("user", "tenant")
legacy_context._decrypt_user_api_key = lambda value: value
legacy_context._effective_ai_policy = lambda *args: {}
legacy_context._get_or_create_cfg_ia = lambda *args: None
legacy_context._openai_response = lambda *args: ""
legacy_context._provider_response = lambda *args: ""
legacy_context._require_admin = lambda: None
legacy_context._row = lambda row: vars(row).copy()
legacy_context._upsert_cfg_ia = lambda *args: None
legacy_context._validate_model_provider = lambda *args: None
legacy_context.datetime = datetime
legacy_context.get_db = lambda: None
legacy_context.re = __import__("re")
legacy_context.sql_text = lambda value: value
legacy_context.verify_token = lambda: {}
previous_legacy = sys.modules.get("app.legacy_context")
previous_routes = sys.modules.get("app.api.routes.ai_routes")
sys.modules["app.legacy_context"] = legacy_context
try:
    from app.api.routes.ai_routes import _ai_config_response
finally:
    imported_routes = sys.modules.get("app.api.routes.ai_routes")
    if previous_routes is None:
        sys.modules.pop("app.api.routes.ai_routes", None)
        routes_package = sys.modules.get("app.api.routes")
        if routes_package and getattr(routes_package, "ai_routes", None) is imported_routes:
            delattr(routes_package, "ai_routes")
    else:
        sys.modules["app.api.routes.ai_routes"] = previous_routes
    if previous_legacy is None:
        sys.modules.pop("app.legacy_context", None)
    else:
        sys.modules["app.legacy_context"] = previous_legacy


class AIConfigSecretTests(unittest.TestCase):
    def test_ai_config_response_never_serializes_provider_key(self):
        result = _ai_config_response(SimpleNamespace(provider="openai", api_key="secret", modelo="model"))
        self.assertNotIn("api_key", result)
        self.assertTrue(result["configured"])
        self.assertEqual(result["provider"], "openai")

    def test_unconfigured_ai_config_is_reported_without_secret(self):
        result = _ai_config_response(SimpleNamespace(provider="openai", api_key=None, modelo="model"))
        self.assertNotIn("api_key", result)
        self.assertFalse(result["configured"])


if __name__ == "__main__":
    unittest.main()
