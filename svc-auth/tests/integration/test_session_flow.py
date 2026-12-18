import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")
os.environ.setdefault("KEALEX_CORS_ALLOWED_ORIGINS", "https://app.kealex.test")

from fastapi.testclient import TestClient  # noqa: E402
from jose import jwt  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.routes import auth_routes  # noqa: E402
from app.core.config import KEALEX_SECRET_KEY  # noqa: E402
from app.core.token_settings import load_token_config  # noqa: E402
from app.infrastructure.database.models.auth_models import Base, RoleEnum, Tenant, Usuario  # noqa: E402
from app.infrastructure.database.models.session_models import AuthAuditLog, UserSession  # noqa: E402
from app.infrastructure.database.session import get_db  # noqa: E402
from app.infrastructure.security.bcrypt_hasher import hash_password  # noqa: E402
from app.infrastructure.security.rate_limit import SlidingWindowLimiter  # noqa: E402
from app.main import app  # noqa: E402
from app.shared_auth.tokens import decode_access_token  # noqa: E402

ORIGIN = "https://app.kealex.test"
COOKIE = "kealex_refresh_token"
PASSWORD = "senha-forte-123"
T0 = datetime(2026, 1, 1, 9, 0, 0)


def at(minutes: float, seconds: float = 0) -> datetime:
    return T0 + timedelta(minutes=minutes, seconds=seconds)


class SessionFlowTests(unittest.TestCase):
    def setUp(self):
        self.now = T0
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False)
        with self.SessionLocal() as db:
            db.add(Tenant(id="tenant-1", nome="Escritorio", slug="escritorio", plano="trial", ativo=True,
                          subscription_status="trialing"))
            db.add(Usuario(id="user-1", tenant_id="tenant-1", nome="Ana", email="ana@example.com",
                           senha_hash=hash_password(PASSWORD), role=RoleEnum.advogado, ativo=True))
            db.add(Usuario(id="admin-1", tenant_id="tenant-1", nome="Admin", email="admin@example.com",
                           senha_hash=hash_password(PASSWORD), role=RoleEnum.admin, ativo=True))
            db.commit()

        def override_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_db
        self.clock = patch("app.core.clock.utcnow", side_effect=lambda: self.now)
        self.clock.start()
        # Limitador de login é global ao processo: zera a cada teste.
        auth_routes._login_ip_limiter = SlidingWindowLimiter(limit=5, window_seconds=60)
        auth_routes._login_user_limiter = SlidingWindowLimiter(limit=5, window_seconds=60)
        self.client = TestClient(app, base_url="https://testserver")
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        self.clock.stop()
        app.dependency_overrides.clear()
        self.client.cookies.clear()
        self.engine.dispose()

    # ── helpers ────────────────────────────────────────────────────────────

    def call(self, method, path, *, cookie=None, token=None, json=None, origin=ORIGIN, web=True, headers=None):
        request_headers = {}
        if origin:
            request_headers["Origin"] = origin
        if web:
            request_headers["X-Kealex-Client"] = "web"
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        if cookie:
            request_headers["Cookie"] = f"{COOKIE}={cookie}"
        request_headers.update(headers or {})
        response = self.client.request(method, path, json=json, headers=request_headers)
        self.client.cookies.clear()
        return response

    def login(self, email="ana@example.com", remember=False):
        response = self.call("POST", "/k1/lex/auth/login",
                             json={"email": email, "senha": PASSWORD, "rememberMe": remember})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["accessToken"], response.cookies.get(COOKIE)

    def refresh(self, cookie, **kwargs):
        return self.call("POST", "/k1/lex/auth/refresh", cookie=cookie, **kwargs)

    def activity(self, token, background=False):
        headers = {"X-Background-Request": "true"} if background else None
        return self.call("POST", "/k1/lex/auth/activity", token=token, headers=headers)

    def audit_events(self):
        with self.SessionLocal() as db:
            return [row.event for row in db.query(AuthAuditLog).order_by(AuthAuditLog.id).all()]

    def session_for(self, email):
        user_id = "admin-1" if email.startswith("admin") else "user-1"
        with self.SessionLocal() as db:
            return db.query(UserSession).filter_by(user_id=user_id).order_by(UserSession.created_at.desc()).first()

    # ── login ──────────────────────────────────────────────────────────────

    def test_login_sets_session_only_cookie_and_session_bound_token(self):
        response = self.call("POST", "/k1/lex/auth/login",
                             json={"email": "ana@example.com", "senha": PASSWORD})
        self.assertEqual(response.status_code, 200)
        set_cookie = response.headers["set-cookie"]
        for attribute in ("HttpOnly", "Secure", "SameSite=none", "Path=/k1/lex/auth"):
            self.assertIn(attribute, set_cookie)
        self.assertNotIn("Max-Age", set_cookie)

        claims = decode_access_token(load_token_config(), response.json()["accessToken"], now=self.now)
        session = self.session_for("ana@example.com")
        self.assertEqual(claims["session_id"], session.id)
        self.assertEqual(claims["tenant_id"], "tenant-1")
        self.assertEqual(claims["exp"] - claims["iat"], 15 * 60)

    def test_remember_me_sets_thirty_day_cookie_for_common_user(self):
        response = self.call("POST", "/k1/lex/auth/login",
                             json={"email": "ana@example.com", "senha": PASSWORD, "rememberMe": True})
        self.assertIn(f"Max-Age={30 * 24 * 60 * 60}", response.headers["set-cookie"])

    def test_remember_me_is_never_granted_to_admin(self):
        response = self.call("POST", "/k1/lex/auth/login",
                             json={"email": "admin@example.com", "senha": PASSWORD, "rememberMe": True})
        self.assertNotIn("Max-Age", response.headers["set-cookie"])

    def test_login_rate_limit_blocks_sixth_attempt_in_a_minute(self):
        for _ in range(5):
            self.call("POST", "/k1/lex/auth/login", json={"email": "ana@example.com", "senha": "errada-123"})
        response = self.call("POST", "/k1/lex/auth/login", json={"email": "ana@example.com", "senha": PASSWORD})
        self.assertEqual(response.status_code, 429)

    def test_failed_login_is_audited_without_password(self):
        self.call("POST", "/k1/lex/auth/login", json={"email": "ana@example.com", "senha": "senha-errada-999"})
        self.assertIn("login_failed", self.audit_events())
        with self.SessionLocal() as db:
            for row in db.query(AuthAuditLog).all():
                for value in (row.user_id, row.tenant_id, row.session_id, row.event, row.ip, row.user_agent):
                    self.assertNotIn("senha-errada-999", str(value))

    # ── ociosidade ─────────────────────────────────────────────────────────

    def test_active_user_stays_connected_for_hours(self):
        token, cookie = self.login()
        for minute in range(5, 181, 5):
            self.now = at(minute)
            response = self.refresh(cookie)
            self.assertEqual(response.status_code, 200, f"caiu em {minute} min: {response.text}")
            token, cookie = response.json()["accessToken"], response.cookies.get(COOKIE)
            self.assertEqual(self.activity(token).status_code, 200)
        self.now = at(185)
        self.assertEqual(self.refresh(cookie).status_code, 200)

    def test_reading_for_twenty_minutes_with_activity_signal_keeps_session(self):
        token, cookie = self.login()
        # Renovação em segundo plano antes de cada expiração do access token (15 min).
        self.now = at(14)
        response = self.refresh(cookie)
        token, cookie = response.json()["accessToken"], response.cookies.get(COOKIE)
        self.now = at(19)
        self.assertEqual(self.activity(token).status_code, 200)
        self.now = at(33)
        response = self.refresh(cookie)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.activity(response.json()["accessToken"]).status_code, 200)

    def test_thirty_minutes_without_interaction_expires_despite_background_polling(self):
        _, cookie = self.login()
        for minute in (10, 20, 25):
            self.now = at(minute)
            response = self.refresh(cookie)
            self.assertEqual(response.status_code, 200)
            cookie = response.cookies.get(COOKIE)
            self.assertEqual(self.activity(response.json()["accessToken"], background=True).status_code, 200)
        self.now = at(31)
        response = self.refresh(cookie)
        self.assertEqual(response.status_code, 401)
        self.assertIn("idle_expired", self.audit_events())
        self.assertEqual(self.session_for("ana@example.com").revoked_reason, "idle_expired")

    def test_admin_expires_after_fifteen_minutes_idle(self):
        _, cookie = self.login("admin@example.com")
        self.now = at(16)
        self.assertEqual(self.refresh(cookie).status_code, 401)

    def test_activity_response_reports_two_minute_warning_then_continue_renews(self):
        token, cookie = self.login()
        self.now = at(28)
        token = self.refresh(cookie).json()["accessToken"]
        warning = self.activity(token, background=True).json()
        self.assertEqual(warning["idleRemainingSeconds"], 120)
        self.assertEqual(warning["warningBeforeSeconds"], 120)
        renewed = self.activity(token).json()
        self.assertEqual(renewed["idleRemainingSeconds"], 30 * 60)

    def test_expired_session_seen_by_activity_is_revoked(self):
        token, cookie = self.login("admin@example.com")
        self.now = at(14)
        token = self.refresh(cookie).json()["accessToken"]
        self.now = at(15, 30)
        self.assertEqual(self.activity(token).status_code, 401)
        self.assertEqual(self.session_for("admin@example.com").revoked_reason, "idle_expired")

    def test_activity_is_limited_to_once_per_minute(self):
        token, _ = self.login()
        self.now = at(5)
        self.assertEqual(self.activity(token).status_code, 200)
        self.now = at(5, 30)
        self.assertEqual(self.activity(token).status_code, 429)
        self.now = at(6)
        self.assertEqual(self.activity(token).status_code, 200)

    def test_activity_rejects_token_from_other_audience(self):
        from app.shared_auth.tokens import TokenConfig, issue_access_token

        foreign = issue_access_token(
            TokenConfig(secret="unit-test-secret", issuer="svc-auth", audience="outro-sistema"),
            user_id="user-1", tenant_id="tenant-1", role="advogado", session_id="x", now=self.now,
        )
        self.assertEqual(self.activity(foreign).status_code, 401)

    # ── refresh, reuso e concorrência ──────────────────────────────────────

    def test_reuse_of_rotated_token_revokes_whole_session(self):
        _, cookie_a = self.login()
        self.now = at(1)
        response = self.refresh(cookie_a)
        self.assertEqual(response.status_code, 200)
        cookie_b = response.cookies.get(COOKIE)
        self.now = at(1, 11)
        self.assertEqual(self.refresh(cookie_a).status_code, 401)
        self.assertIn("token_reuse", self.audit_events())
        self.assertEqual(self.refresh(cookie_b).status_code, 401)

    def test_concurrent_refresh_inside_grace_does_not_revoke_session(self):
        _, cookie_a = self.login()
        self.now = at(1)
        cookie_b = self.refresh(cookie_a).cookies.get(COOKIE)
        self.now = at(1, 3)
        self.assertEqual(self.refresh(cookie_a).status_code, 401)
        self.now = at(1, 4)
        self.assertEqual(self.refresh(cookie_b).status_code, 200)
        self.assertNotIn("token_reuse", self.audit_events())

    def test_logout_in_one_tab_ends_the_session_everywhere(self):
        _, cookie = self.login()
        response = self.call("POST", "/k1/lex/auth/logout", cookie=cookie)
        self.assertEqual(response.status_code, 204)
        self.assertIn("logout", self.audit_events())
        self.assertEqual(self.refresh(cookie).status_code, 401)

    def test_refresh_does_not_extend_idle_window(self):
        _, cookie = self.login()
        self.now = at(29)
        cookie = self.refresh(cookie).cookies.get(COOKIE)
        self.now = at(31)
        self.assertEqual(self.refresh(cookie).status_code, 401)

    # ── CSRF ───────────────────────────────────────────────────────────────

    def test_refresh_rejects_untrusted_origin_and_missing_client_header(self):
        _, cookie = self.login()
        self.assertEqual(self.refresh(cookie, origin="https://evil.example").status_code, 403)
        self.assertEqual(self.refresh(cookie, origin=None).status_code, 403)
        self.assertEqual(self.refresh(cookie, web=False).status_code, 403)

    # ── conversão do cookie antigo ─────────────────────────────────────────

    def _legacy_refresh_token(self):
        # jose valida exp pelo relógio real, então o token legado é gerado relativo ao relógio real.
        from datetime import timezone

        real_now = datetime.now(timezone.utc)
        return jwt.encode(
            {"sub": "user-1", "tenant_id": "tenant-1", "token_type": "refresh",
             "exp": int((real_now + timedelta(days=5)).timestamp())},
            KEALEX_SECRET_KEY, algorithm="HS256",
        )

    def test_legacy_refresh_cookie_is_converted_once_to_session_cookie(self):
        legacy = self._legacy_refresh_token()
        response = self.refresh(legacy)
        self.assertEqual(response.status_code, 200)
        new_cookie = response.cookies.get(COOKIE)
        self.assertNotEqual(new_cookie, legacy)
        self.assertIsNotNone(self.session_for("ana@example.com"))
        self.assertEqual(self.refresh(new_cookie).status_code, 200)

    def test_legacy_refresh_cookie_refused_when_disabled(self):
        with patch.dict(os.environ, {"SESSION_LEGACY_REFRESH_ENABLED": "false"}):
            self.assertEqual(self.refresh(self._legacy_refresh_token()).status_code, 401)

    # ── auditoria ──────────────────────────────────────────────────────────

    def test_audit_and_sessions_never_store_raw_refresh_token(self):
        _, cookie = self.login()
        self.now = at(1)
        self.refresh(cookie)
        with self.SessionLocal() as db:
            stored_values = []
            for row in db.query(UserSession).all():
                stored_values.extend(str(getattr(row, c.name)) for c in UserSession.__table__.columns)
            for row in db.query(AuthAuditLog).all():
                stored_values.extend(str(getattr(row, c.name)) for c in AuthAuditLog.__table__.columns)
        self.assertFalse(any(cookie in value for value in stored_values))


if __name__ == "__main__":
    unittest.main()
