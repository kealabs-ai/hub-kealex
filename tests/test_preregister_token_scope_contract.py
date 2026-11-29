import ast
import os
import json
import subprocess
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")
os.environ.setdefault("KEALEX_JWT_SECRET", "unit-test-only")
os.environ.setdefault("SECRET_KEY", "unit-test-only")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")

from app.core.config import ALGORITHM, KEALEX_SECRET_KEY
from app.infrastructure.security.jwt_provider import verify_checkout_token, verify_identity_token


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
JWT_GUARDS = [
    "app/infrastructure/security/jwt_provider.py",
    "svc-activities/app/infrastructure/security/jwt_provider.py",
    "svc-auth/app/infrastructure/security/jwt_provider.py",
    "svc-arquivos/app/main.py",
    "svc-clientes/app/infrastructure/security/jwt_provider.py",
    "svc-configuracoes/app/api/dependencies.py",
    "svc-cobrancas/app/api/dependencies.py",
    "svc-documentos/app/api/dependencies.py",
    "svc-escritorios/app/api/dependencies.py",
    "svc-financeiro/app/api/dependencies.py",
    "svc-integracoes/app/infrastructure/security/jwt_provider.py",
    "svc-prazos/app/api/dependencies.py",
    "svc-processos/app/api/dependencies.py",
    "svc-repositorios/app/api/dependencies.py",
    "svc-usuarios/app/infrastructure/security/jwt_provider.py",
]
JWT_DECODE_ALLOWLIST = set(JWT_GUARDS)
RUNTIME_GUARDS = [
    (".", "app.infrastructure.security.jwt_provider", "verify_identity_token", False),
    ("svc-activities", "app.infrastructure.security.jwt_provider", "verify_token", True),
    ("svc-auth", "app.infrastructure.security.jwt_provider", "verify_token", False),
    ("svc-arquivos", "app.main", "current_owner", True),
    ("svc-clientes", "app.infrastructure.security.jwt_provider", "verify_token", True),
    ("svc-configuracoes", "app.api.dependencies", "verify_token", True),
    ("svc-cobrancas", "app.api.dependencies", "verify_token", True),
    ("svc-documentos", "app.api.dependencies", "verify_token", True),
    ("svc-escritorios", "app.api.dependencies", "verify_token", True),
    ("svc-financeiro", "app.api.dependencies", "verify_token", True),
    ("svc-integracoes", "app.infrastructure.security.jwt_provider", "verify_token", True),
    ("svc-prazos", "app.api.dependencies", "verify_token", True),
    ("svc-processos", "app.api.dependencies", "verify_token", True),
    ("svc-repositorios", "app.api.dependencies", "verify_token", True),
    ("svc-usuarios", "app.infrastructure.security.jwt_provider", "verify_token", True),
]
RUNTIME_PROBE = r'''
import importlib
import json
import os
import sys
from datetime import datetime, timedelta
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt

owners = json.loads(sys.argv[1])
for relative_root, module_name, function_name, needs_db in owners:
    service_root = os.path.abspath(relative_root)
    sys.path.insert(0, service_root)
    for loaded_module in list(sys.modules):
        if loaded_module == "app" or loaded_module.startswith("app."):
            del sys.modules[loaded_module]
    try:
        module = importlib.import_module(module_name)
        verifier = getattr(module, function_name)
        token = jwt.encode({
            "sub": "user-1", "tenant_id": "tenant-1", "role": "advogado",
            "pre": True, "exp": datetime.utcnow() + timedelta(minutes=5),
        }, "unit-test-only", algorithm="HS256")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        try:
            if needs_db:
                verifier(credentials, db=object())
            else:
                verifier(credentials)
        except HTTPException as error:
            if error.status_code != 403:
                raise RuntimeError(f"{relative_root}: expected 403, received {error.status_code}")
        else:
            raise RuntimeError(f"{relative_root}: checkout-only token was accepted")
    finally:
        sys.path.remove(service_root)
        for loaded_module in list(sys.modules):
            if loaded_module == "app" or loaded_module.startswith("app."):
                del sys.modules[loaded_module]
print(f"{len(owners)} general JWT guard owners denied the checkout-only token")
'''


class PreRegisterTokenScopeContractTests(unittest.TestCase):
    def setUp(self):
        claims = {
            "sub": "user-1", "tenant_id": "tenant-1", "role": "advogado",
            "pre": True, "exp": datetime.utcnow() + timedelta(minutes=5),
        }
        encoded = jwt.encode(claims, KEALEX_SECRET_KEY, algorithm=ALGORITHM)
        self.credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=encoded)

    def test_central_general_authentication_rejects_checkout_token(self):
        with self.assertRaises(HTTPException) as error:
            verify_identity_token(self.credentials)
        self.assertEqual(error.exception.status_code, 403)

    def test_central_checkout_authentication_accepts_checkout_token(self):
        self.assertTrue(verify_checkout_token(self.credentials)["pre"])

    def test_every_general_jwt_owner_rejects_checkout_only_claim(self):
        for relative_path in JWT_GUARDS:
            source = (REPOSITORY_ROOT / relative_path).read_text(encoding="utf-8")
            with self.subTest(path=relative_path):
                self.assertRegex(source, r'(?:payload|claims)\.get\("pre"\) is True')

    def test_all_production_jwt_decoders_are_in_the_reviewed_inventory(self):
        discovered = set()
        excluded = {".git", ".venv", ".venv312", "tests", "__pycache__"}
        for source_path in REPOSITORY_ROOT.rglob("*.py"):
            if any(part in excluded for part in source_path.parts):
                continue
            tree = ast.parse(source_path.read_text(encoding="utf-8-sig"), filename=str(source_path))
            jwt_module_names = set()
            jose_module_names = set()
            decoder_names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for imported in node.names:
                        if imported.name == "jose.jwt":
                            jwt_module_names.add(imported.asname or "jose")
                        elif imported.name == "jose":
                            jose_module_names.add(imported.asname or "jose")
                elif isinstance(node, ast.ImportFrom) and node.module in {"jose", "jose.jwt"}:
                    for imported in node.names:
                        if imported.name == "jwt":
                            jwt_module_names.add(imported.asname or imported.name)
                        elif imported.name == "decode":
                            decoder_names.add(imported.asname or imported.name)

            uses_jwt_decode = False
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                function = node.func
                if isinstance(function, ast.Name) and function.id in decoder_names:
                    uses_jwt_decode = True
                elif isinstance(function, ast.Attribute) and function.attr == "decode":
                    owner = function.value
                    if isinstance(owner, ast.Name) and owner.id in jwt_module_names:
                        uses_jwt_decode = True
                    elif (
                        isinstance(owner, ast.Attribute)
                        and owner.attr == "jwt"
                        and isinstance(owner.value, ast.Name)
                        and owner.value.id in jose_module_names
                    ):
                        uses_jwt_decode = True
            if uses_jwt_decode:
                discovered.add(source_path.relative_to(REPOSITORY_ROOT).as_posix())
        self.assertEqual(discovered, JWT_DECODE_ALLOWLIST)

    def test_every_runtime_jwt_owner_rejects_checkout_token_before_database_access(self):
        environment = os.environ.copy()
        environment.update({
            "KEALEX_SECRET_KEY": "unit-test-only",
            "KEALEX_JWT_SECRET": "unit-test-only",
            "SECRET_KEY": "unit-test-only",
            "KEALEX_DATABASE_URL": "mysql+pymysql://unit:unit@127.0.0.1/unit",
            "KEALEX_ASAAS_BASE_URL": "https://api-sandbox.asaas.com/v3",
        })
        owners = [
            (str(REPOSITORY_ROOT / relative_root), module_name, function_name, needs_db)
            for relative_root, module_name, function_name, needs_db in RUNTIME_GUARDS
        ]
        result = subprocess.run(
            [sys.executable, "-c", RUNTIME_PROBE, json.dumps(owners)],
            cwd=REPOSITORY_ROOT,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("15 general JWT guard owners denied", result.stdout)

    def test_only_checkout_routes_use_the_scoped_checkout_dependency(self):
        service_routes = (REPOSITORY_ROOT / "svc-auth/app/api/routes/billing_routes.py").read_text(encoding="utf-8")
        central_routes = (REPOSITORY_ROOT / "app/api/routes/auth_routes.py").read_text(encoding="utf-8")
        for source in (service_routes, central_routes):
            with self.subTest(owner="billing routes"):
                self.assertEqual(source.count("Depends(verify_checkout_token)"), 3)
                for route in ("criar_cliente_asaas", "assinar", "billing_status"):
                    self.assertRegex(
                        source,
                        rf"def {route}\b[^\n]*Depends\(verify_checkout_token\)",
                    )


if __name__ == "__main__":
    unittest.main()
