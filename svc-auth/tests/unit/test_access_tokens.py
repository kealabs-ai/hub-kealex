import filecmp
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")

from jose import jwt  # noqa: E402

from app.shared_auth.tokens import (  # noqa: E402
    TokenConfig,
    TokenExpiredError,
    TokenInvalidError,
    decode_access_token,
    issue_access_token,
)

T0 = datetime(2026, 1, 1, 9, 0, 0, tzinfo=timezone.utc)
CONFIG = TokenConfig(secret="unit-test-secret", issuer="svc-auth", audience="kealex", access_ttl=timedelta(minutes=15))
OTHER_SECRET = TokenConfig(secret="another-secret", issuer="svc-auth", audience="kealex")


def _issue(config=CONFIG, now=T0, **overrides):
    params = {
        "user_id": "user-1",
        "tenant_id": "tenant-1",
        "role": "advogado",
        "session_id": "session-1",
        "escritorio_id": "office-1",
    }
    params.update(overrides)
    return issue_access_token(config, now=now, **params)


class AccessTokenIssueAndDecodeTests(unittest.TestCase):
    def test_round_trip_keeps_required_claims(self):
        token = _issue()
        claims = decode_access_token(CONFIG, token, now=T0)
        self.assertEqual(claims["sub"], "user-1")
        self.assertEqual(claims["tenant_id"], "tenant-1")
        self.assertEqual(claims["role"], "advogado")
        self.assertEqual(claims["session_id"], "session-1")
        self.assertEqual(claims["escritorio_id"], "office-1")
        self.assertEqual(claims["iss"], "svc-auth")
        self.assertEqual(claims["aud"], "kealex")
        self.assertEqual(claims["token_type"], "access")

    def test_default_ttl_is_fifteen_minutes(self):
        claims = decode_access_token(CONFIG, _issue(), now=T0)
        self.assertEqual(claims["exp"] - claims["iat"], 15 * 60)

    def test_valid_until_exp_and_rejected_after(self):
        token = _issue()
        self.assertIsNotNone(decode_access_token(CONFIG, token, now=T0 + timedelta(minutes=14, seconds=59)))
        with self.assertRaises(TokenExpiredError):
            decode_access_token(CONFIG, token, now=T0 + timedelta(minutes=15))

    def test_issue_requires_session_id_and_tenant(self):
        with self.assertRaises(ValueError):
            _issue(session_id="")
        with self.assertRaises(ValueError):
            _issue(tenant_id="")

    def test_missing_token_is_invalid(self):
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, "", now=T0)


class AccessTokenRejectionTests(unittest.TestCase):
    def test_rejects_invalid_signature(self):
        token = _issue(config=OTHER_SECRET)
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_other_issuer(self):
        token = _issue(config=TokenConfig(secret="unit-test-secret", issuer="outro-servico", audience="kealex"))
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_other_audience(self):
        token = _issue(config=TokenConfig(secret="unit-test-secret", issuer="svc-auth", audience="outro-sistema"))
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_refresh_token_used_as_access(self):
        refresh = jwt.encode(
            {"sub": "user-1", "tenant_id": "tenant-1", "session_id": "s", "role": "advogado",
             "token_type": "refresh", "iat": int(T0.timestamp()),
             "exp": int((T0 + timedelta(days=30)).timestamp()), "iss": "svc-auth", "aud": "kealex"},
            "unit-test-secret", algorithm="HS256",
        )
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, refresh, now=T0)

    def test_rejects_token_without_session_id(self):
        token = jwt.encode(
            {"sub": "user-1", "tenant_id": "tenant-1", "role": "advogado", "token_type": "access",
             "iat": int(T0.timestamp()), "exp": int((T0 + timedelta(minutes=15)).timestamp()),
             "iss": "svc-auth", "aud": "kealex"},
            "unit-test-secret", algorithm="HS256",
        )
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_token_without_expiration(self):
        token = jwt.encode(
            {"sub": "user-1", "tenant_id": "tenant-1", "role": "advogado", "session_id": "s",
             "token_type": "access", "iat": int(T0.timestamp()), "iss": "svc-auth", "aud": "kealex"},
            "unit-test-secret", algorithm="HS256",
        )
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_unsigned_none_algorithm(self):
        # Token "alg: none" montado à mão (o jose não gera esse formato).
        import base64
        import json

        def b64(data: dict) -> str:
            raw = json.dumps(data, separators=(",", ":")).encode()
            return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

        payload = {"sub": "user-1", "tenant_id": "tenant-1", "role": "advogado", "session_id": "s",
                   "token_type": "access", "iat": int(T0.timestamp()),
                   "exp": int((T0 + timedelta(minutes=15)).timestamp()), "iss": "svc-auth", "aud": "kealex"}
        token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64(payload)}."
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_rejects_token_issued_in_the_future(self):
        token = _issue(now=T0 + timedelta(hours=1))
        with self.assertRaises(TokenInvalidError):
            decode_access_token(CONFIG, token, now=T0)

    def test_error_messages_never_echo_the_token(self):
        token = _issue(config=OTHER_SECRET)
        with self.assertRaises(TokenInvalidError) as caught:
            decode_access_token(CONFIG, token, now=T0)
        self.assertNotIn(token, str(caught.exception))


class TokenConfigTests(unittest.TestCase):
    def test_secret_is_not_shown_in_repr(self):
        self.assertNotIn("unit-test-secret", repr(CONFIG))

    def test_rejects_empty_secret_and_unsupported_algorithm(self):
        with self.assertRaises(ValueError):
            TokenConfig(secret="", issuer="svc-auth", audience="kealex")
        with self.assertRaises(ValueError):
            TokenConfig(secret="s", issuer="svc-auth", audience="kealex", algorithm="none")

    def test_load_token_config_defaults(self):
        from app.core.token_settings import load_token_config

        with patch.dict(os.environ, {}, clear=True):
            os.environ["KEALEX_SECRET_KEY"] = "unit-test-secret"
            config = load_token_config()
        self.assertEqual(config.issuer, "svc-auth")
        self.assertIsNone(config.audience)
        self.assertEqual(config.access_ttl, timedelta(minutes=15))
        self.assertEqual(config.algorithm, "HS256")

    def test_runtime_tokens_have_no_audience_claim_and_decode_without_audience(self):
        # Regressão: aud no token fazia serviços com python-jose (sem audience) rejeitarem tudo -> 401 e logout.
        from app.core.token_settings import load_token_config

        with patch.dict(os.environ, {"KEALEX_SECRET_KEY": "unit-test-secret", "JWT_AUDIENCE": "kealex"}):
            config = load_token_config()
        token = issue_access_token(config, user_id="u1", tenant_id="t1", role="advogado",
                                   session_id="s1", now=T0)
        self.assertNotIn("aud", jwt.get_unverified_claims(token))
        # Validação no estilo dos outros serviços: sem audience informada.
        claims = jwt.decode(token, "unit-test-secret", algorithms=["HS256"], options={"verify_exp": False})
        self.assertEqual(claims["sub"], "u1")

    def test_load_token_config_ignores_jwt_algorithm_from_environment(self):
        # Regressão: JWT_ALGORITHM=RS256 no ambiente derrubava a emissão de token no login (HTTP 500).
        from app.core.token_settings import load_token_config

        with patch.dict(os.environ, {"JWT_ALGORITHM": "RS256", "KEALEX_SECRET_KEY": "unit-test-secret"}):
            config = load_token_config()
        self.assertEqual(config.algorithm, "HS256")

    def test_load_token_config_rejects_invalid_ttl(self):
        from app.core.token_settings import load_token_config

        with patch.dict(os.environ, {"JWT_ACCESS_TTL_MIN": "0"}):
            with self.assertRaises(RuntimeError):
                load_token_config()


class SharedLibrarySyncTests(unittest.TestCase):
    def test_service_copy_matches_canonical_library(self):
        canonical = SERVICE_ROOT.parent / "shared" / "kealex_auth" / "kealex_auth"
        if not canonical.is_dir():
            self.skipTest("biblioteca canônica não disponível neste contexto de build")
        copy = SERVICE_ROOT / "app" / "shared_auth"
        for name in ("__init__.py", "tokens.py"):
            self.assertTrue(
                filecmp.cmp(canonical / name, copy / name, shallow=False),
                f"{name} diverge da fonte; rode scripts/sync_shared_auth.py",
            )


if __name__ == "__main__":
    unittest.main()
