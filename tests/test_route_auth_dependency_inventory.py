import ast
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
ROUTE_ROOTS = [REPOSITORY_ROOT / "app/api/routes", *REPOSITORY_ROOT.glob("svc-*/app/api/routes")]
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}

# Public model catalogs, health checks, and OAuth GET relays whose separate authenticated completion validates signed state.
REVIEWED_NO_DEPENDENCY_ROUTES = {
    ("app/api/routes/ai_routes.py", "get_modelos_disponiveis", "GET", "/k1/lex/configuracoes/ia/modelos"),
    ("app/api/routes/system_routes.py", "health_simple", "GET", "/health"),
    ("app/api/routes/system_routes.py", "health", "GET", "/k1/lex/health"),
    ("svc-configuracoes/app/api/routes/configuration_routes.py", "get_modelos_disponiveis", "GET", "/k1/lex/configuracoes/ia/modelos"),
    ("svc-documentos/app/api/routes/document_analysis_routes.py", "google_drive_oauth_callback", "GET", "/configuracoes/google-drive/oauth/callback"),
    ("svc-documentos/app/api/routes/google_drive_integration_routes.py", "google_callback", "GET", "/callback"),
}


def _contains_auth_dependency(node):
    if node is None:
        return False
    return any(
        isinstance(child, ast.Call)
        and isinstance(child.func, ast.Name)
        and child.func.id in {"Depends", "Security"}
        for child in ast.walk(node)
    )


def _module_router_dependencies(tree):
    routers = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        value = node.value
        if not isinstance(value, ast.Call) or not isinstance(value.func, ast.Name):
            continue
        if value.func.id not in {"APIRouter", "FastAPI"}:
            continue
        if not any(keyword.arg == "dependencies" and _contains_auth_dependency(keyword.value) for keyword in value.keywords):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        routers.update(target.id for target in targets if isinstance(target, ast.Name))
    return routers


def _routes_without_auth_dependency():
    unguarded = set()
    for route_root in ROUTE_ROOTS:
        if not route_root.exists():
            continue
        for source in route_root.rglob("*.py"):
            tree = ast.parse(source.read_text(encoding="utf-8-sig"), filename=str(source))
            router_dependencies = _module_router_dependencies(tree)
            for function in ast.walk(tree):
                if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                route_decorators = []
                for decorator in function.decorator_list:
                    call = decorator if isinstance(decorator, ast.Call) else None
                    target = call.func if call else decorator
                    if not isinstance(target, ast.Attribute) or target.attr not in HTTP_METHODS:
                        continue
                    router_name = target.value.id if isinstance(target.value, ast.Name) else None
                    if router_name in router_dependencies:
                        continue
                    if call and any(keyword.arg == "dependencies" and _contains_auth_dependency(keyword.value) for keyword in call.keywords):
                        continue
                    if call and call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
                        route_decorators.append((target.attr.upper(), call.args[0].value))
                if not route_decorators:
                    continue
                arguments = [*function.args.defaults, *(function.args.kw_defaults or [])]
                arguments.extend(arg.annotation for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs])
                if any(_contains_auth_dependency(item) for item in arguments):
                    continue
                relative = source.relative_to(REPOSITORY_ROOT).as_posix()
                for method, path in route_decorators:
                    unguarded.add((relative, function.name, method, path))
    return unguarded


class RouteAuthDependencyInventoryTests(unittest.TestCase):
    def test_every_route_without_visible_auth_dependency_is_explicitly_reviewed(self):
        self.assertEqual(_routes_without_auth_dependency(), REVIEWED_NO_DEPENDENCY_ROUTES)


if __name__ == "__main__":
    unittest.main()
