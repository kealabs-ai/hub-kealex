import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.application.session.service import (  # noqa: E402
    AuditEvent,
    create_session,
    record_audit,
    revoke_session,
)
from app.core.session_settings import SessionSettings  # noqa: E402
from app.infrastructure.database.models.auth_models import Base  # noqa: E402
from app.infrastructure.database.models.session_models import AuthAuditLog, UserSession  # noqa: E402

SETTINGS = SessionSettings(
    idle_timeout_min=30,
    idle_timeout_admin_min=15,
    warning_before_min=2,
    activity_ping_min=5,
    remember_me_enabled=True,
    remember_me_days=30,
    reauth_valid_min=5,
    cleanup_retention_days=90,
)
NOW = datetime(2026, 1, 1, 9, 0, 0)
USER = SimpleNamespace(id="user-1", tenant_id="tenant-1", role="advogado")


class SessionServiceTests(unittest.TestCase):
    def setUp(self):
        # Banco em memória, somente para este teste. Nunca aponta para MySQL compartilhado.
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine, tables=[UserSession.__table__, AuthAuditLog.__table__])
        self.db = sessionmaker(bind=self.engine)()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create(self, role="advogado", remember=False, ip="10.0.0.1", user_agent="agent"):
        session, raw = create_session(
            self.db,
            user_id=USER.id,
            tenant_id=USER.tenant_id,
            role=role,
            remember_me_requested=remember,
            ip=ip,
            user_agent=user_agent,
            settings=SETTINGS,
            now=NOW,
        )
        self.db.commit()
        return session, raw

    def test_stores_only_hash_of_refresh_token(self):
        session, raw = self._create()
        stored = self.db.query(UserSession).filter_by(id=session.id).one()
        self.assertNotEqual(stored.refresh_token_hash, raw)
        self.assertEqual(len(stored.refresh_token_hash), 64)
        for column in UserSession.__table__.columns:
            value = getattr(stored, column.name)
            if isinstance(value, str):
                self.assertNotIn(raw, value)

    def test_each_login_gets_a_new_session_id(self):
        first, _ = self._create()
        second, _ = self._create()
        self.assertNotEqual(first.id, second.id)

    def test_admin_remember_me_is_stored_as_false(self):
        session, _ = self._create(role="admin", remember=True)
        self.assertFalse(session.remember_me)

    def test_common_user_remember_me_is_stored_as_true(self):
        session, _ = self._create(role="advogado", remember=True)
        self.assertTrue(session.remember_me)

    def test_created_and_activity_timestamps_start_equal(self):
        session, _ = self._create()
        self.assertEqual(session.created_at, NOW)
        self.assertEqual(session.last_activity_at, NOW)
        self.assertIsNone(session.revoked_at)

    def test_ip_and_user_agent_are_truncated_to_column_size(self):
        session, _ = self._create(ip="1" * 80, user_agent="u" * 400)
        self.assertEqual(len(session.ip), 45)
        self.assertEqual(len(session.user_agent), 255)

    def test_revoke_keeps_first_revocation(self):
        session, _ = self._create()
        revoke_session(self.db, session, reason="logout", now=NOW)
        revoke_session(self.db, session, reason="idle_expired", now=datetime(2026, 1, 2))
        self.db.commit()
        stored = self.db.query(UserSession).filter_by(id=session.id).one()
        self.assertEqual(stored.revoked_reason, "logout")
        self.assertEqual(stored.revoked_at, NOW)

    def test_audit_records_event_without_secrets(self):
        session, raw = self._create()
        record_audit(
            self.db,
            event=AuditEvent.login,
            user_id=USER.id,
            tenant_id=USER.tenant_id,
            session_id=session.id,
            ip="10.0.0.1",
            user_agent="agent",
            now=NOW,
        )
        self.db.commit()
        entry = self.db.query(AuthAuditLog).one()
        self.assertEqual(entry.event, "login")
        self.assertEqual(entry.session_id, session.id)
        for column in AuthAuditLog.__table__.columns:
            value = getattr(entry, column.name)
            if isinstance(value, str):
                self.assertNotIn(raw, value)

    def test_audit_rejects_unknown_event(self):
        with self.assertRaises(ValueError):
            record_audit(
                self.db,
                event="unknown_event",
                user_id=None,
                tenant_id=None,
                session_id=None,
                ip=None,
                user_agent=None,
                now=NOW,
            )


if __name__ == "__main__":
    unittest.main()
