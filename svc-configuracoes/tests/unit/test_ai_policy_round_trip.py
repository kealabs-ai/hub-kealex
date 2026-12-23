import os
import unittest

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.routes.agent_routes import (
    get_ai_user_policy,
    list_ai_plan_policies,
    save_ai_plan_policy,
    save_ai_user_policy,
)
from app.api.schemas.agent_schema import AIPlanPolicyIn, AIUserPolicyIn
from app.application.use_cases.ai_policy import AI_DEFAULT_MENUS
from app.infrastructure.database.models.configuration_model import AIPlanPolicy, AIUserPolicy, Base

TENANT = "tenant-test"
USER = "user-test"
ADMIN = {"tenant_id": TENANT, "role": "admin", "sub": "admin-test"}


class AIPolicyRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine, tables=[AIPlanPolicy.__table__, AIUserPolicy.__table__])
        with self.engine.begin() as conn:
            conn.execute(text("CREATE TABLE tenants (id TEXT, plano TEXT)"))
            conn.execute(text("CREATE TABLE usuarios (id TEXT, tenant_id TEXT)"))
            conn.execute(text("INSERT INTO usuarios (id, tenant_id) VALUES (:u, :t)"), {"u": USER, "t": TENANT})
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_plan_menus_saved_with_acompanhamento_are_returned_by_list(self):
        menus = ["/processos", "/acompanhar-processo", "/kea-store"]
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=menus), db=self.db, payload=ADMIN)
        self.db.close()
        self.db = Session(self.engine)
        plans = list_ai_plan_policies(db=self.db, payload=ADMIN)
        professional = next(p for p in plans if p["plan_key"] == "professional")
        self.assertIn("/acompanhar-processo", professional["allowed_menus"])
        self.assertEqual(professional["allowed_menus"], menus)

    def test_default_menus_include_new_modules(self):
        self.assertIn("/acompanhar-processo", AI_DEFAULT_MENUS)
        self.assertIn("/kea-store", AI_DEFAULT_MENUS)

    def test_user_policy_put_returns_lists_not_json_strings(self):
        response = save_ai_user_policy(
            USER,
            AIUserPolicyIn(allowed_menus=["/acompanhar-processo"], allowed_models=["openai:gpt-4o-mini"]),
            db=self.db,
            payload=ADMIN,
        )
        self.assertEqual(response["allowed_menus"], ["/acompanhar-processo"])
        self.assertEqual(response["allowed_models"], ["openai:gpt-4o-mini"])

    def test_user_policy_get_matches_put_shape(self):
        put = save_ai_user_policy(USER, AIUserPolicyIn(allowed_menus=["/kea-store"]), db=self.db, payload=ADMIN)
        got = get_ai_user_policy(USER, db=self.db, payload=ADMIN)
        self.assertEqual(got["allowed_menus"], put["allowed_menus"])
        self.assertEqual(got["allowed_menus"], ["/kea-store"])

    def test_user_policy_inherit_keeps_null(self):
        response = save_ai_user_policy(USER, AIUserPolicyIn(allowed_menus=None), db=self.db, payload=ADMIN)
        self.assertIsNone(response["allowed_menus"])


    def _set_tenant_plan(self, plan):
        with self.engine.begin() as conn:
            conn.execute(text("INSERT INTO tenants (id, plano) VALUES (:t, :p)"), {"t": TENANT, "p": plan})

    def _add_user(self, user_id, menus):
        with self.engine.begin() as conn:
            conn.execute(text("INSERT INTO usuarios (id, tenant_id) VALUES (:u, :t)"), {"u": user_id, "t": TENANT})
        save_ai_user_policy(user_id, AIUserPolicyIn(allowed_menus=menus), db=self.db, payload=ADMIN)

    def test_added_plan_module_reaches_existing_list_exception_without_removing_others(self):
        self._set_tenant_plan("professional")
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos"]), db=self.db, payload=ADMIN)
        self._add_user("advogado-1", ["/processos", "/intimacoes"])
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos", "/calculadoras"]), db=self.db, payload=ADMIN)
        got = get_ai_user_policy("advogado-1", db=self.db, payload=ADMIN)
        self.assertEqual(got["allowed_menus"], ["/processos", "/intimacoes", "/calculadoras"])

    def test_user_inheriting_plan_is_not_touched(self):
        self._set_tenant_plan("professional")
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos"]), db=self.db, payload=ADMIN)
        self._add_user("advogado-2", None)
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos", "/kea-store"]), db=self.db, payload=ADMIN)
        self.assertIsNone(get_ai_user_policy("advogado-2", db=self.db, payload=ADMIN)["allowed_menus"])

    def test_plan_not_used_by_tenant_does_not_change_user_exceptions(self):
        self._set_tenant_plan("starter")
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos"]), db=self.db, payload=ADMIN)
        self._add_user("advogado-3", ["/processos"])
        save_ai_plan_policy("professional", AIPlanPolicyIn(allowed_menus=["/processos", "/calculadoras"]), db=self.db, payload=ADMIN)
        self.assertEqual(get_ai_user_policy("advogado-3", db=self.db, payload=ADMIN)["allowed_menus"], ["/processos"])


if __name__ == "__main__":
    unittest.main()
