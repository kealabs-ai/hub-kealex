import re
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class LoggingPrivacyConfigTests(unittest.TestCase):
    def test_all_uvicorn_images_disable_raw_access_logs(self):
        dockerfiles = [REPOSITORY_ROOT / "Dockerfile", *REPOSITORY_ROOT.glob("svc-*/Dockerfile")]
        commands = [
            (path, line)
            for path in dockerfiles
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.lstrip().startswith("CMD") and '"uvicorn"' in line
        ]
        self.assertEqual(len(commands), 15)
        for path, command in commands:
            with self.subTest(dockerfile=path.relative_to(REPOSITORY_ROOT)):
                self.assertIn("--no-access-log", command)

    def test_nginx_access_log_contains_only_redacted_technical_fields(self):
        config = (REPOSITORY_ROOT / "api-gateway" / "nginx.conf").read_text(encoding="utf-8")
        match = re.search(r'log_format kealex_redacted "([^"]+)";', config)
        self.assertIsNotNone(match)
        log_format = match.group(1)
        for field in ("$request_method", "$status", "$body_bytes_sent", "$request_time"):
            self.assertIn(field, log_format)
        self.assertNotRegex(log_format, r"\$(?:request|request_uri|args|remote_addr|http_[A-Za-z_]+)(?:\W|$)")
        self.assertIn("access_log /dev/stdout kealex_redacted;", config)
        self.assertIn("error_log /dev/stderr crit;", config)

    def test_fiscalapi_error_logs_omit_internal_consultation_ids(self):
        paths = (
            REPOSITORY_ROOT / "app" / "application" / "use_cases" / "fiscalapi_certificates.py",
            REPOSITORY_ROOT / "svc-integracoes" / "app" / "application" / "use_cases" / "fiscalapi_certificates.py",
        )
        for path in paths:
            with self.subTest(handler=path.relative_to(REPOSITORY_ROOT)):
                lines = [line for line in path.read_text(encoding="utf-8").splitlines() if "FiscalAPI consultation failed" in line]
                self.assertEqual(len(lines), 1)
                self.assertIn("status=%s code=%s", lines[0])
                self.assertNotIn("request_id", lines[0])
                self.assertNotIn("row.id", lines[0])
    def test_application_logs_suppress_sql_and_http_client_detail(self):
        configs = (
            REPOSITORY_ROOT / "app" / "legacy_context.py",
            REPOSITORY_ROOT / "svc-cobrancas" / "app" / "main.py",
            REPOSITORY_ROOT / "svc-processos" / "app" / "main.py",
        )
        logger_names = ("sqlalchemy.engine", "httpx", "httpcore", "requests", "urllib3")
        for path in configs:
            source = path.read_text(encoding="utf-8")
            with self.subTest(config=path.relative_to(REPOSITORY_ROOT)):
                for logger_name in logger_names:
                    self.assertTrue(
                        f"'{logger_name}'" in source or f'"{logger_name}"' in source,
                        logger_name,
                    )
                self.assertIn("logging.getLogger(_logger_name).setLevel(logging.WARNING)", source)
        for path in configs[:2]:
            self.assertIn("logging.basicConfig(level=logging.INFO", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()