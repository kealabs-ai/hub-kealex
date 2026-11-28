import socketserver
import struct
import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))

from app.infrastructure.security.antivirus import MalwareDetectedError, ScannerUnavailableError, scan_file


class ClamdHandler(socketserver.StreamRequestHandler):
    def handle(self):
        command = bytearray()
        while not command.endswith(b"\0"):
            data = self.rfile.read(1)
            if not data:
                return
            command.extend(data)
        if command != b"zINSTREAM\0":
            return
        content = bytearray()
        while True:
            size_data = self.rfile.read(4)
            if len(size_data) != 4:
                return
            size = struct.unpack(">I", size_data)[0]
            if size == 0:
                break
            content.extend(self.rfile.read(size))
        self.server.received_content = bytes(content)
        self.request.sendall(self.server.reply + b"\0")


class ClamdServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, reply):
        super().__init__(("127.0.0.1", 0), ClamdHandler)
        self.reply = reply
        self.received_content = None


class RepositoryAntivirusTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "staged.pdf"
        self.content = b"%PDF-1.7 isolated repository test"
        self.path.write_bytes(self.content)

    def tearDown(self):
        self.temp_dir.cleanup()

    def scan_reply(self, reply):
        server = ClamdServer(reply)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            scan_file(self.path, "127.0.0.1", server.server_address[1], timeout=2)
            return server.received_content
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_streams_file_and_accepts_only_clean_verdict(self):
        self.assertEqual(self.scan_reply(b"stream: OK"), self.content)

    def test_detected_malware_is_distinguished(self):
        with self.assertRaises(MalwareDetectedError):
            self.scan_reply(b"stream: Eicar-Test-Signature FOUND")

    def test_unknown_or_error_verdict_fails_closed(self):
        for verdict in (b"stream: NOTFOUND", b"INSTREAM size limit exceeded. ERROR"):
            with self.subTest(verdict=verdict):
                with self.assertRaises(ScannerUnavailableError):
                    self.scan_reply(verdict)

    def test_empty_host_fails_closed_without_network_access(self):
        with self.assertRaises(ScannerUnavailableError):
            scan_file(self.path, "")

    def test_invalid_chunk_size_fails_closed_without_network_access(self):
        for chunk_size in (0, -1, 0x100000000, True, 1.5):
            with self.subTest(chunk_size=chunk_size), patch(
                "app.infrastructure.security.antivirus.socket.create_connection"
            ) as connect:
                with self.assertRaises(ScannerUnavailableError):
                    scan_file(self.path, "clamd-test", chunk_size=chunk_size)
                connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
