import os
import unittest
from unittest.mock import patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://user:password@localhost/test"
os.environ["KEALEX_SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient

from app.infrastructure.database.models.processo_model import Base
from app.main import app


class AppIntegrationTests(unittest.TestCase):
    def test_health_and_process_routes(self):
        with patch.object(Base.metadata, "create_all"):
            with TestClient(app) as client:
                response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy", "service": "svc-processos"})

        paths = {route.path for route in app.routes}
        route_keys = {
            (route.path, method)
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        for prefix in ("/k1/lex", "/v1/lex"):
            for suffix in (
                "/processos", "/processos/get", "/processos/update", "/processos/delete",
                "/processos/avancar-fase", "/processos/{process_id}/clients",
                "/processos/{process_id}/parties", "/processos-acompanhados",
                "/processos-acompanhados/consultar",
                "/processos-acompanhados/{processo_id}/atualizar",
                "/processos-acompanhados/{processo_id}/historico",
            ):
                self.assertIn(prefix + suffix, paths)

        for path, method in route_keys:
            if path.startswith("/k1/lex/processos"):
                v1_path = path.replace("/k1/lex/", "/v1/lex/", 1)
                self.assertIn((v1_path, method), route_keys)

        routes_by_key = {
            (route.path, method): route
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        self.assertEqual(routes_by_key[("/v1/lex/processos", "POST")].status_code, 201)
        self.assertEqual(routes_by_key[("/k1/lex/processos", "POST")].status_code, 201)
        self.assertEqual(routes_by_key[("/v1/lex/processos/{process_id}/parties", "POST")].status_code, 201)
        self.assertEqual(routes_by_key[("/k1/lex/processos/{process_id}/parties", "POST")].status_code, 201)
