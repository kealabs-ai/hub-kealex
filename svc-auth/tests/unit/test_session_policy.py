import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

from app.application.session.policy import (  # noqa: E402
    effective_remember_me,
    hash_refresh_token,
    idle_timeout,
    is_idle_expired,
    new_refresh_token,
    same_token_hash,
)
from app.core.session_settings import SessionSettings, load_session_settings  # noqa: E402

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
T0 = datetime(2026, 1, 1, 9, 0, 0)


class IdleExpiryTests(unittest.TestCase):
    def test_activity_signal_renews_idle_window(self):
        # Lê e rola a tela sem requisições; o sinal de atividade move last_activity_at para 20 min.
        last_activity = T0 + timedelta(minutes=20)
        timeout = idle_timeout("advogado", False, SETTINGS)
        self.assertFalse(is_idle_expired(last_activity, T0 + timedelta(minutes=40), timeout))

    def test_common_user_expires_after_30_minutes_idle(self):
        timeout = idle_timeout("advogado", False, SETTINGS)
        self.assertFalse(is_idle_expired(T0, T0 + timedelta(minutes=30), timeout))
        self.assertTrue(is_idle_expired(T0, T0 + timedelta(minutes=30, seconds=1), timeout))

    def test_admin_expires_after_15_minutes_idle(self):
        timeout = idle_timeout("admin", False, SETTINGS)
        self.assertFalse(is_idle_expired(T0, T0 + timedelta(minutes=15), timeout))
        self.assertTrue(is_idle_expired(T0, T0 + timedelta(minutes=15, seconds=1), timeout))

    def test_session_age_is_not_an_input_to_expiry(self):
        # A função só recebe last_activity_at: idade da sessão não influencia o resultado.
        last_activity = T0 - timedelta(minutes=5)
        timeout = idle_timeout("advogado", False, SETTINGS)
        self.assertFalse(is_idle_expired(last_activity, T0, timeout))

    def test_remember_me_uses_30_day_idle_limit(self):
        timeout = idle_timeout("advogado", True, SETTINGS)
        self.assertEqual(timeout, timedelta(days=30))
        self.assertFalse(is_idle_expired(T0, T0 + timedelta(days=29), timeout))
        self.assertTrue(is_idle_expired(T0, T0 + timedelta(days=31), timeout))


class RememberMeTests(unittest.TestCase):
    def test_remember_me_granted_for_common_user(self):
        self.assertTrue(effective_remember_me("advogado", True, SETTINGS))

    def test_remember_me_never_granted_for_admin(self):
        self.assertFalse(effective_remember_me("admin", True, SETTINGS))

    def test_remember_me_disabled_by_environment(self):
        disabled = SessionSettings(**{**SETTINGS.__dict__, "remember_me_enabled": False})
        self.assertFalse(effective_remember_me("advogado", True, disabled))

    def test_remember_me_off_when_not_requested(self):
        self.assertFalse(effective_remember_me("advogado", False, SETTINGS))


class RefreshTokenHashTests(unittest.TestCase):
    def test_hash_is_sha256_hex_and_never_equals_raw_token(self):
        raw = new_refresh_token()
        digest = hash_refresh_token(raw)
        self.assertEqual(len(digest), 64)
        self.assertNotEqual(digest, raw)
        self.assertEqual(digest, hash_refresh_token(raw))

    def test_tokens_are_unique(self):
        self.assertNotEqual(new_refresh_token(), new_refresh_token())

    def test_same_token_hash_compares_values(self):
        digest = hash_refresh_token("abc")
        self.assertTrue(same_token_hash(digest, hash_refresh_token("abc")))
        self.assertFalse(same_token_hash(digest, hash_refresh_token("abd")))


class SessionSettingsTests(unittest.TestCase):
    def test_defaults_match_specification(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = load_session_settings()
        self.assertEqual(settings.idle_timeout_min, 30)
        self.assertEqual(settings.idle_timeout_admin_min, 15)
        self.assertEqual(settings.warning_before_min, 2)
        self.assertEqual(settings.activity_ping_min, 5)
        self.assertTrue(settings.remember_me_enabled)
        self.assertEqual(settings.remember_me_days, 30)
        self.assertEqual(settings.reauth_valid_min, 5)
        self.assertEqual(settings.cleanup_retention_days, 90)

    def test_environment_overrides_values(self):
        env = {"SESSION_IDLE_TIMEOUT_MIN": "45", "SESSION_REMEMBER_ME_ENABLED": "false"}
        with patch.dict(os.environ, env, clear=True):
            settings = load_session_settings()
        self.assertEqual(settings.idle_timeout_min, 45)
        self.assertFalse(settings.remember_me_enabled)

    def test_invalid_value_fails_closed(self):
        with patch.dict(os.environ, {"SESSION_IDLE_TIMEOUT_MIN": "zero"}, clear=True):
            with self.assertRaises(RuntimeError):
                load_session_settings()

    def test_non_positive_value_fails_closed(self):
        with patch.dict(os.environ, {"SESSION_IDLE_TIMEOUT_ADMIN_MIN": "0"}, clear=True):
            with self.assertRaises(RuntimeError):
                load_session_settings()


if __name__ == "__main__":
    unittest.main()
