import os
import unittest
from unittest.mock import patch

os.environ["KEALEX_DATABASE_URL"] = "mysql+pymysql://user:password@localhost/test"
os.environ["KEALEX_SECRET_KEY"] = "test-secret"

from jose import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from sqlalchemy.exc import OperationalError

from app.api.dependencies import get_embedder, get_vector_store
from app.core.config import ALGORITHM, KEALEX_SECRET_KEY, RAG_HYBRID_ALPHA
from app.infrastructure.database.models import Base, RagDocumento
from app.infrastructure.database.session import get_db
from app.infrastructure.embeddings.openai_embeddings import EmbeddingUnavailable
from app.main import app
from tests.fake_vector_store import FakeVectorStore

TENANT_A = "tenant-a"
TENANT_B = "tenant-b"
ADV_1 = "advogado-1"
ADV_2 = "advogado-2"
ADMIN_A = "admin-a"
CLIENTE_A = "cliente-a"


def _vector(text_value: str) -> list[float]:
    """Vetor determinístico de frequência de letras: textos com palavras parecidas ficam próximos."""
    lowered = text_value.lower()
    return [float(lowered.count(letter)) for letter in "abcdefghijklmnopqrstuvwxyz"]


class FakeEmbedder:
    """Substitui o provedor pago de embeddings. Registra as chamadas para validar o que seria enviado."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls: list[list[str]] = []

    def __call__(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self.fail:
            raise EmbeddingUnavailable("O provedor de embeddings respondeu com erro (500).")
        return [_vector(item) for item in texts]


def _token(sub: str, tenant_id: str, role: str) -> dict:
    token = jwt.encode({"sub": sub, "tenant_id": tenant_id, "role": role}, KEALEX_SECRET_KEY, algorithm=ALGORITHM)
    return {"Authorization": f"Bearer {token}"}


class RagRoutesTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        # Somente tabelas do próprio serviço e as lidas por leitura de escopo, em SQLite em memória.
        Base.metadata.create_all(self.engine, tables=[RagDocumento.__table__])
        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE tenants (id TEXT PRIMARY KEY, ativo INTEGER, plano TEXT, "
                "trial_expires_at TEXT, subscription_status TEXT, subscription_expires_at TEXT)"
            ))
            connection.execute(text("CREATE TABLE processos (id TEXT PRIMARY KEY, tenant_id TEXT, advogado_id TEXT)"))
            for tenant in (TENANT_A, TENANT_B):
                connection.execute(text(
                    "INSERT INTO tenants VALUES (:id, 1, 'trial', '2099-01-01T00:00:00', NULL, NULL)"
                ), {"id": tenant})
        self.session_factory = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)

        def override_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        self.embedder = FakeEmbedder()
        self.store = FakeVectorStore()
        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_embedder] = lambda: self.embedder
        app.dependency_overrides[get_vector_store] = lambda: self.store
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()
        Base.metadata.drop_all(self.engine, tables=[RagDocumento.__table__])
        self.engine.dispose()

    def _insert_processo(self, processo_id: str, tenant_id: str, advogado_id: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text("INSERT INTO processos VALUES (:id, :tenant_id, :advogado_id)"),
                {"id": processo_id, "tenant_id": tenant_id, "advogado_id": advogado_id},
            )

    def _index(self, headers: dict, titulo: str, conteudo: str, processo_id=None):
        body = {"titulo": titulo, "conteudo": conteudo}
        if processo_id:
            body["processoId"] = processo_id
        return self.client.post("/k1/lex/rag/documentos", json=body, headers=headers)

    def test_health_and_both_route_prefixes_are_registered(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "healthy", "service": "svc-kea-rag"})
        paths = {(route.path, method) for route in app.routes for method in getattr(route, "methods", set())}
        for prefix in ("/k1/lex", "/v1/lex"):
            self.assertIn((prefix + "/rag/documentos", "POST"), paths)
            self.assertIn((prefix + "/rag/documentos", "GET"), paths)
            self.assertIn((prefix + "/rag/busca", "POST"), paths)

    def test_admin_indexes_document_and_search_ranks_relevant_chunk_first(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        created = self._index(headers, "Contrato de honorários", "Cláusula de honorários contratuais e prazo de pagamento.")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["chunkCount"], 1)
        self.assertEqual(len(self.embedder.calls), 1)

        self._index(headers, "Petição inicial", "Requisitos da petição inicial e pedido de tutela.")
        result = self.client.post("/k1/lex/rag/busca", json={"pergunta": "honorários contratuais", "limite": 1}, headers=headers)

        self.assertEqual(result.status_code, 200)
        items = result.json()["resultados"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["documentoTitulo"], "Contrato de honorários")
        self.assertIn("honorários", items[0]["conteudo"])

    def test_search_never_crosses_tenants(self):
        self._index(_token(ADMIN_A, TENANT_A, "admin"), "Contrato A", "contrato de locação do tenant A")
        result = self.client.post(
            "/k1/lex/rag/busca",
            json={"pergunta": "contrato de locação"},
            headers=_token(ADMIN_A, TENANT_B, "admin"),
        )
        self.assertEqual(result.json()["resultados"], [])

    def test_advogado_sees_only_own_documents(self):
        self._index(_token(ADV_1, TENANT_A, "advogado"), "Doc do advogado 1", "contrato do advogado um")
        other = _token(ADV_2, TENANT_A, "advogado")

        self.assertEqual(self.client.get("/k1/lex/rag/documentos", headers=other).json(), [])
        search = self.client.post("/k1/lex/rag/busca", json={"pergunta": "contrato"}, headers=other)
        self.assertEqual(search.json()["resultados"], [])
        own = self.client.get("/k1/lex/rag/documentos", headers=_token(ADV_1, TENANT_A, "advogado"))
        self.assertEqual([doc["titulo"] for doc in own.json()], ["Doc do advogado 1"])

    def test_cliente_role_is_forbidden(self):
        headers = _token(CLIENTE_A, TENANT_A, "cliente")
        self.assertEqual(self.client.get("/k1/lex/rag/documentos", headers=headers).status_code, 403)
        self.assertEqual(self._index(headers, "Qualquer", "texto").status_code, 403)

    def test_process_scope_is_enforced(self):
        self._insert_processo("proc-1", TENANT_A, ADV_1)
        owner = _token(ADV_1, TENANT_A, "advogado")
        other_advogado = _token(ADV_2, TENANT_A, "advogado")

        created = self._index(owner, "Peça do processo", "texto da peça", processo_id="proc-1")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["processoId"], "proc-1")

        self.assertEqual(self._index(other_advogado, "Tentativa", "texto", processo_id="proc-1").status_code, 404)
        self.assertEqual(
            self._index(_token(ADMIN_A, TENANT_B, "admin"), "Tentativa", "texto", processo_id="proc-1").status_code,
            404,
        )

    def test_embedding_failure_returns_502_and_stores_nothing(self):
        self.embedder.fail = True
        headers = _token(ADMIN_A, TENANT_A, "admin")
        response = self._index(headers, "Falha", "texto que não pode ser indexado")

        self.assertEqual(response.status_code, 502)
        self.assertNotIn("texto que não pode", response.text)
        self.embedder.fail = False
        self.assertEqual(self.client.get("/k1/lex/rag/documentos", headers=headers).json(), [])
        self.assertEqual(self.store.chunk_count(TENANT_A), 0)

    def test_delete_removes_document_and_chunks_within_scope(self):
        owner = _token(ADV_1, TENANT_A, "advogado")
        created = self._index(owner, "Para remover", "conteúdo a remover")
        documento_id = created.json()["id"]

        self.assertEqual(
            self.client.delete(f"/k1/lex/rag/documentos/{documento_id}", headers=_token(ADV_2, TENANT_A, "advogado")).status_code,
            404,
        )
        self.assertEqual(self.client.delete(f"/k1/lex/rag/documentos/{documento_id}", headers=owner).status_code, 204)
        self.assertEqual(self.client.get("/k1/lex/rag/documentos", headers=owner).json(), [])
        self.assertEqual(self.store.chunk_count(TENANT_A, documento_id), 0)

    def test_chunks_are_written_to_the_document_tenant_with_file_id(self):
        created = self._index(_token(ADMIN_A, TENANT_A, "admin"), "Doc", "primeiro parágrafo.\n\nsegundo parágrafo.")
        documento_id = created.json()["id"]

        self.assertEqual(self.store.chunk_count(TENANT_B), 0)
        stored = self.store.tenants[TENANT_A][documento_id]
        self.assertEqual([chunk.chunk_index for chunk in stored], list(range(created.json()["chunkCount"])))
        self.assertEqual({chunk.title for chunk in stored}, {"Doc"})
        self.assertEqual({chunk.mime_type for chunk in stored}, {"text/plain"})

    def test_vector_store_outage_returns_503_and_writes_no_metadata(self):
        self.store.fail_writes = True
        headers = _token(ADMIN_A, TENANT_A, "admin")
        response = self._index(headers, "Indisponível", "texto qualquer")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get("/k1/lex/rag/documentos", headers=headers).json(), [])

    def test_mysql_commit_failure_discards_written_vectors(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        with patch("sqlalchemy.orm.session.Session.commit", side_effect=OperationalError("INSERT", {}, Exception("x"))):
            response = self._index(headers, "Falha de banco", "texto que precisa ser desfeito")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.store.chunk_count(TENANT_A), 0)
        self.assertEqual(len(self.store.delete_calls), 1)

    def test_search_passes_scope_file_ids_and_configured_alpha_to_store(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        doc_id = self._index(headers, "Contrato", "cláusula de honorários").json()["id"]

        result = self.client.post("/k1/lex/rag/busca", json={"pergunta": "honorários"}, headers=headers)

        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(self.store.search_calls), 1)
        call = self.store.search_calls[0]
        self.assertEqual(call["tenant_id"], TENANT_A)
        self.assertEqual(call["file_ids"], [doc_id])
        self.assertEqual(call["alpha"], RAG_HYBRID_ALPHA)

    def test_search_without_documents_in_scope_does_not_query_store(self):
        self._index(_token(ADV_1, TENANT_A, "advogado"), "Doc do advogado 1", "contrato do advogado um")
        result = self.client.post(
            "/k1/lex/rag/busca",
            json={"pergunta": "contrato"},
            headers=_token(ADV_2, TENANT_A, "advogado"),
        )

        self.assertEqual(result.json()["resultados"], [])
        self.assertEqual(self.store.search_calls, [])

    def test_search_restricted_to_requested_document_ids(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        first = self._index(headers, "Contrato A", "cláusula de honorários do contrato A").json()["id"]
        second = self._index(headers, "Contrato B", "cláusula de honorários do contrato B").json()["id"]

        result = self.client.post(
            "/k1/lex/rag/busca",
            json={"pergunta": "honorários", "documentoIds": [second]},
            headers=headers,
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.store.search_calls[-1]["file_ids"], [second])
        self.assertNotIn(first, self.store.search_calls[-1]["file_ids"])

    def test_empty_document_ids_returns_nothing_without_store_call(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        self._index(headers, "Contrato", "cláusula de honorários")
        calls_before = len(self.store.search_calls)

        result = self.client.post("/k1/lex/rag/busca", json={"pergunta": "honorários", "documentoIds": []}, headers=headers)

        self.assertEqual(result.json()["resultados"], [])
        self.assertEqual(len(self.store.search_calls), calls_before)

    def test_document_ids_outside_scope_are_ignored(self):
        advogado_1 = _token(ADV_1, TENANT_A, "advogado")
        foreign = self._index(advogado_1, "Doc do advogado 1", "contrato do advogado um").json()["id"]
        calls_before = len(self.store.search_calls)

        result = self.client.post(
            "/k1/lex/rag/busca",
            json={"pergunta": "contrato", "documentoIds": [foreign]},
            headers=_token(ADV_2, TENANT_A, "advogado"),
        )

        self.assertEqual(result.json()["resultados"], [])
        self.assertEqual(len(self.store.search_calls), calls_before)

    def test_search_outage_returns_503(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        self._index(headers, "Contrato", "cláusula de honorários")
        self.store.fail_search = True

        response = self.client.post("/k1/lex/rag/busca", json={"pergunta": "honorários"}, headers=headers)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("Traceback", response.text)

    def test_search_result_cites_document_title_from_mysql(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        self._index(headers, "Petição com nome próprio", "pedido de tutela urgente")

        items = self.client.post("/k1/lex/rag/busca", json={"pergunta": "tutela"}, headers=headers).json()["resultados"]

        self.assertEqual(items[0]["documentoTitulo"], "Petição com nome próprio")
        self.assertEqual(items[0]["ordem"], 0)
        self.assertIn("documentoId", items[0])

    def test_empty_content_is_rejected_before_provider_call(self):
        response = self._index(_token(ADMIN_A, TENANT_A, "admin"), "Vazio", "   ")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.embedder.calls, [])

    def test_requests_without_token_are_rejected(self):
        response = self.client.get("/k1/lex/rag/documentos")
        self.assertIn(response.status_code, (401, 403))

    def test_logs_never_contain_document_content(self):
        headers = _token(ADMIN_A, TENANT_A, "admin")
        secret = "CPF 52998224725 segredo do cliente"
        with self.assertLogs("app.application.use_cases.document_service", level="INFO") as captured:
            self._index(headers, "Sigiloso", secret)
        joined = "\n".join(captured.output)
        self.assertNotIn("52998224725", joined)
        self.assertNotIn("segredo do cliente", joined)


if __name__ == "__main__":
    unittest.main()
