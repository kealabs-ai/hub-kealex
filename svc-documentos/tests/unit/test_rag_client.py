import io
import json
import os
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from app.infrastructure import rag_client
from app.infrastructure.rag_client import RagError

ENV = {"KEALEX_RAG_BASE_URL": "http://rag.internal:8000/", "KEALEX_RAG_TIMEOUT_SECONDS": "5"}


def _response(payload=None, raw=None):
    body = raw if raw is not None else json.dumps(payload if payload is not None else {}).encode("utf-8")
    context = MagicMock()
    context.__enter__.return_value.read.return_value = body
    return context


def _http_error(code, body=b"conteudo sensivel do documento"):
    return HTTPError("http://rag.internal:8000/x", code, "erro", {}, io.BytesIO(body))


class RagClientTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, ENV, clear=False)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_missing_base_url_fails_closed_without_network(self):
        with patch.dict(os.environ, {"KEALEX_RAG_BASE_URL": ""}), patch.object(rag_client, "urlopen") as opened:
            with self.assertRaises(RagError):
                rag_client.index_document("token", "a.txt", "texto")
        opened.assert_not_called()

    def test_index_sends_session_token_and_returns_document_id(self):
        with patch.object(rag_client, "urlopen", return_value=_response({"id": "doc-1"})) as opened:
            document_id = rag_client.index_document("session-token", "x" * 300, "texto extraído")

        self.assertEqual(document_id, "doc-1")
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "http://rag.internal:8000/k1/lex/rag/documentos")
        self.assertEqual(request.get_header("Authorization"), "Bearer session-token")
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(len(body["titulo"]), 255)
        self.assertEqual(body["conteudo"], "texto extraído")

    def test_index_without_identifier_is_an_error(self):
        with patch.object(rag_client, "urlopen", return_value=_response({"status": "ok"})):
            with self.assertRaises(RagError):
                rag_client.index_document("token", "a.txt", "texto")

    def test_search_restricts_to_document_ids_and_returns_results(self):
        results = [{"documentoId": "doc-1", "conteudo": "trecho"}, "lixo"]
        with patch.object(rag_client, "urlopen", return_value=_response({"resultados": results})) as opened:
            items = rag_client.search("token", "pergunta", ["doc-1"], 7)

        body = json.loads(opened.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(body, {"pergunta": "pergunta", "documentoIds": ["doc-1"], "limite": 7})
        self.assertEqual(items, [{"documentoId": "doc-1", "conteudo": "trecho"}])

    def test_search_without_document_ids_makes_no_call(self):
        with patch.object(rag_client, "urlopen") as opened:
            self.assertEqual(rag_client.search("token", "pergunta", []), [])
        opened.assert_not_called()

    def test_http_error_keeps_only_status_and_never_echoes_body(self):
        with patch.object(rag_client, "urlopen", side_effect=_http_error(503)):
            with self.assertRaises(RagError) as raised:
                rag_client.search("token", "pergunta", ["doc-1"])

        self.assertEqual(raised.exception.status, 503)
        self.assertNotIn("sensivel", str(raised.exception))

    def test_network_failure_is_reported_without_details(self):
        with patch.object(rag_client, "urlopen", side_effect=URLError("connection refused to 10.0.0.5")):
            with self.assertRaises(RagError) as raised:
                rag_client.index_document("token", "a.txt", "texto")

        self.assertNotIn("10.0.0.5", str(raised.exception))

    def test_invalid_json_is_an_error(self):
        with patch.object(rag_client, "urlopen", return_value=_response(raw=b"<html>")):
            with self.assertRaises(RagError):
                rag_client.index_document("token", "a.txt", "texto")

    def test_delete_treats_missing_document_as_removed(self):
        with patch.object(rag_client, "urlopen", side_effect=_http_error(404)):
            rag_client.delete_document("token", "doc-1")

    def test_delete_other_failures_are_raised(self):
        with patch.object(rag_client, "urlopen", side_effect=_http_error(500)):
            with self.assertRaises(RagError):
                rag_client.delete_document("token", "doc-1")

    def test_delete_escapes_document_id_in_path(self):
        with patch.object(rag_client, "urlopen", return_value=_response(raw=b"")) as opened:
            rag_client.delete_document("token", "a/../b")

        self.assertEqual(opened.call_args.args[0].full_url, "http://rag.internal:8000/k1/lex/rag/documentos/a%2F..%2Fb")
        self.assertEqual(opened.call_args.args[0].method, "DELETE")


if __name__ == "__main__":
    unittest.main()
