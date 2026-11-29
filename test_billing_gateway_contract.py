import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class BillingGatewayContractTests(unittest.TestCase):
    def test_traefik_profiles_route_both_aliases_to_billing_service(self):
        base = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        production = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")

        self.assertIn("PathPrefix(`/v1/lex/cobrancas`) || PathPrefix(`/k1/lex/cobrancas`)", base)
        self.assertIn("PathPrefix(`/v1/lex/usuarios`) || PathPrefix(`/k1/lex/usuarios`)", base)
        self.assertIn("stripprefix.prefixes=/v1/lex,/k1/lex", base)
        self.assertIn("traefik.http.routers.hubkealex.priority=1", base)
        self.assertIn("traefik.http.routers.svc-cobrancas.priority=300", base)
        self.assertIn("PathPrefix(`/v1/lex/documentos`) || PathPrefix(`/k1/lex/documentos`)", base)
        self.assertIn("traefik.http.routers.kealex-documentos.priority=300", base)

        self.assertIn("PathPrefix(`/v1/lex/cobrancas`) || PathPrefix(`/k1/lex/cobrancas`)", production)
        self.assertIn("PathPrefix(`/v1/lex/usuarios`) || PathPrefix(`/k1/lex/usuarios`)", production)
        self.assertIn("stripprefix.prefixes=/v1/lex,/k1/lex", production)
        self.assertIn("traefik.http.routers.kealex-cobrancas.priority=300", production)
        self.assertIn("traefik.http.routers.kealex-gw.priority=1", production)
        for domain in ("documentos", "financeiro", "prazos"):
            self.assertIn(
                f"PathPrefix(`/v1/lex/{domain}`) || PathPrefix(`/k1/lex/{domain}`)",
                production,
            )
            self.assertIn(f"traefik.http.routers.kealex-{domain}.priority=300", production)

        billing_priority = int(re.search(r"kealex-cobrancas\.priority=(\d+)", production).group(1))
        gateway_priority = int(re.search(r"kealex-gw\.priority=(\d+)", production).group(1))
        self.assertGreater(billing_priority, gateway_priority)

    def test_nginx_profile_routes_both_aliases_to_canonical_services(self):
        nginx = (ROOT / "api-gateway" / "nginx.conf").read_text(encoding="utf-8")
        hostinger = (ROOT / "docker-compose.hostinger.yml").read_text(encoding="utf-8")
        gateway_block = hostinger.split("  # API principal", maxsplit=1)[0]

        for domain, service in (
            ("processos", "svc-processos"),
            ("usuarios", "svc-usuarios"),
            ("cobrancas", "svc-cobrancas"),
            ("documentos", "svc-documentos"),
            ("financeiro", "svc-financeiro"),
            ("prazos", "svc-prazos"),
        ):
            for version in ("v1", "k1"):
                prefix = f"/{version}/lex/{domain}"
                self.assertIn(f"location ^~ {prefix} {{", nginx)
                self.assertIn(f"proxy_pass http://{service}:8000;", nginx)
            self.assertIn(f"      - {service}", gateway_block)

    def test_hostinger_nginx_upstreams_are_declared_and_start_with_gateway(self):
        nginx = (ROOT / "api-gateway" / "nginx.conf").read_text(encoding="utf-8")
        hostinger = (ROOT / "docker-compose.hostinger.yml").read_text(encoding="utf-8")
        service_block = hostinger.split("services:", maxsplit=1)[1].rsplit("\nnetworks:", maxsplit=1)[0]
        service_names = set(re.findall(r"(?m)^  ([A-Za-z0-9_-]+):\s*$", service_block))
        upstreams = set(re.findall(r"proxy_pass http://([A-Za-z0-9_-]+):8000;", nginx))
        gateway_block = service_block.split("  api-gateway:", maxsplit=1)[1].split("\n  # API principal", maxsplit=1)[0]
        dependencies = set(re.findall(r"(?m)^      - ([A-Za-z0-9_-]+)$", gateway_block))

        self.assertTrue(upstreams <= service_names, f"Undeclared Nginx upstreams: {upstreams - service_names}")
        self.assertTrue(upstreams <= dependencies, f"Upstreams missing from gateway depends_on: {upstreams - dependencies}")
        self.assertIn("location ^~ /v1/lex/arquivos {", nginx)
        self.assertIn("location ^~ /v1/lex/clientes {", nginx)
        self.assertIn("location ^~ /v1/lex/processos {", nginx)
        self.assertIn("location ^~ /k1/lex/processos {", nginx)
        self.assertIn("kealex-uploads:/data/uploads", service_block)

    def test_production_gateway_build_context_has_nginx_dockerfile(self):
        dockerfile = (ROOT / "api-gateway" / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM nginx:alpine", dockerfile)
        self.assertIn("RUN apk add --no-cache curl", dockerfile)
        self.assertIn("COPY nginx.conf /etc/nginx/conf.d/default.conf", dockerfile)


if __name__ == "__main__":
    unittest.main()
