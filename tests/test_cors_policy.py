import ast
import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


def _cors_policy_sources():
    sources = [ROOT / "app" / "main.py", *sorted(ROOT.glob("svc-*/app/main.py"))]
    policies = []
    for main_path in sources:
        main_source = main_path.read_text(encoding="utf-8")
        if "CORSMiddleware" not in main_source:
            continue
        main_tree = ast.parse(main_source)
        middleware = next(
            node for node in ast.walk(main_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_middleware"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "CORSMiddleware"
        )
        variable = next(
            keyword.value.id for keyword in middleware.keywords
            if keyword.arg == "allow_origins" and isinstance(keyword.value, ast.Name)
        )
        policy_path = main_path.parent / "core" / "config.py" if variable == "CORS_ALLOWED_ORIGINS" else main_path
        tree = ast.parse(policy_path.read_text(encoding="utf-8"))
        assignment = next(
            node for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == variable for target in node.targets)
        )
        guard = next(
            node for node in tree.body
            if isinstance(node, ast.If) and "wildcard is forbidden" in ast.dump(node)
        )
        policies.append((main_path.relative_to(ROOT), variable, ast.Module(body=[assignment, guard], type_ignores=[])))
    return policies


class CorsPolicyTests(unittest.TestCase):
    def test_every_cors_policy_accepts_explicit_origins_and_rejects_wildcard(self):
        policies = _cors_policy_sources()
        self.assertEqual(len(policies), 14)
        for path, variable, policy in policies:
            with self.subTest(service=str(path), configured="explicit"):
                namespace = {
                    "os": SimpleNamespace(
                        getenv=lambda _key, _default="": "https://app.example.test, https://www.example.test"
                    )
                }
                exec(compile(policy, str(path), "exec"), namespace)
                self.assertEqual(namespace[variable], ["https://app.example.test", "https://www.example.test"])
            with self.subTest(service=str(path), configured="wildcard"):
                namespace = {"os": SimpleNamespace(getenv=lambda _key, _default="": "*")}
                with self.assertRaisesRegex(RuntimeError, "wildcard is forbidden"):
                    exec(compile(policy, str(path), "exec"), namespace)

    def test_hostinger_compose_passes_allowlist_and_has_no_wildcard_default(self):
        lines = (ROOT / "docker-compose.hostinger.yml").read_text(encoding="utf-8").splitlines()
        compose = "\n".join(lines)
        self.assertNotIn("KEALEX_CORS_ALLOWED_ORIGINS:-*", compose)
        services = (
            "svc-auth", "svc-clientes", "svc-documentos", "svc-integracoes",
            "svc-financeiro", "svc-prazos", "svc-usuarios", "svc-configuracoes",
            "svc-escritorios", "svc-cobrancas", "svc-processos", "svc-activities",
        )
        for service in services:
            with self.subTest(service=service):
                start = lines.index(f"  {service}:")
                end = next(
                    (index for index in range(start + 1, len(lines)) if lines[index].startswith("  ") and not lines[index].startswith("    ") and lines[index].endswith(":")),
                    len(lines),
                )
                block = "\n".join(lines[start:end])
                self.assertIn("KEALEX_CORS_ALLOWED_ORIGINS", block)


if __name__ == "__main__":
    unittest.main()