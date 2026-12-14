import io
import json
import socket
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from fastapi import HTTPException

from app.infrastructure import datajud_client as client

OK_BODY = {"hits": {"hits": [{"_source": {"numeroProcesso": "10050317820248260604"}}]}}


def _ok_response():
    response = MagicMock()
    response.read.return_value = json.dumps(OK_BODY).encode("utf-8")
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


def _http_error(code):
    return HTTPError(url="https://example.invalid", code=code, msg="erro", hdrs=None, fp=io.BytesIO(b""))


class DataJudClientTests(unittest.TestCase):
    def setUp(self):
        sleep_patch = patch.object(client.time, "sleep")
        self.sleep = sleep_patch.start()
        self.addCleanup(sleep_patch.stop)

    def _call(self, side_effect):
        urlopen_patch = patch.object(client, "urlopen", side_effect=side_effect)
        mock = urlopen_patch.start()
        self.addCleanup(urlopen_patch.stop)
        return mock

    def test_returns_json_on_success(self):
        mock = self._call([_ok_response()])
        result = client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(result, OK_BODY)
        self.assertEqual(mock.call_count, 1)

    def test_retries_once_after_server_error_then_succeeds(self):
        mock = self._call([_http_error(503), _ok_response()])
        result = client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(result, OK_BODY)
        self.assertEqual(mock.call_count, 2)
        self.sleep.assert_called_once_with(client.DATAJUD_RETRY_DELAY_SECONDS)

    def test_server_error_twice_returns_502_with_status(self):
        mock = self._call([_http_error(504), _http_error(504)])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertIn("504", ctx.exception.detail)
        self.assertEqual(mock.call_count, 2)

    def test_timeout_is_not_retried(self):
        mock = self._call([socket.timeout("timed out")])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertIn("demorou para responder", ctx.exception.detail)
        self.assertEqual(mock.call_count, 1)

    def test_timeout_wrapped_in_urlerror_is_treated_as_timeout(self):
        mock = self._call([URLError(socket.timeout("timed out"))])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertIn("demorou para responder", ctx.exception.detail)
        self.assertEqual(mock.call_count, 1)

    def test_connection_error_retried_then_502(self):
        mock = self._call([URLError("connection refused"), URLError("connection refused")])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertIn("Não foi possível conectar", ctx.exception.detail)
        self.assertEqual(mock.call_count, 2)

    def test_invalid_key_is_not_retried_and_message_has_no_key(self):
        mock = self._call([_http_error(401)])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-secreta-123", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertNotIn("chave-secreta-123", ctx.exception.detail)
        self.assertEqual(mock.call_count, 1)

    def test_rate_limit_returns_503_without_retry(self):
        mock = self._call([_http_error(429)])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertEqual(mock.call_count, 1)

    def test_invalid_json_returns_502(self):
        response = _ok_response()
        response.read.return_value = b"<html>gateway</html>"
        self._call([response])
        with self.assertRaises(HTTPException) as ctx:
            client.consultar_datajud("tjsp", "chave-fake", "10050317820248260604")
        self.assertEqual(ctx.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
