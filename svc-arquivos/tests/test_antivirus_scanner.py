import socketserver
import struct
import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from app.infrastructure.security.antivirus import (
    MalwareDetectedError,
    ScannerUnavailableError,
    scan_file,
)


class _ClamdHandler(socketserver.StreamRequestHandler):
    def _read_command(self):
        command = bytearray()
        while not command.endswith(b"\0"):
            byte = self.rfile.read(1)
            if not byte:
                return bytes(command)
            command.extend(byte)
        return bytes(command)

    def handle(self):
        command = self._read_command()
        if command != b"zINSTREAM\0":
            return
        content = bytearray()
        while True:
            size_bytes = self.rfile.read(4)
            if len(size_bytes) != 4:
                return
            size = struct.unpack(">I", size_bytes)[0]
            if size == 0:
                break
            chunk = self.rfile.read(size)
            if len(chunk) != size:
                return
            content.extend(chunk)
        self.server.received_content = bytes(content)
        self.request.sendall(self.server.reply + b"\0")


class _ClamdServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, reply):
        super().__init__(("127.0.0.1", 0), _ClamdHandler)
        self.reply = reply
        self.received_content = None


class AntivirusScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "staged.pdf"
        self.content = b"%PDF-1.7 isolated test bytes"
        self.path.write_bytes(self.content)

    def tearDown(self):
        self.temp_dir.cleanup()

    def scan_against(self, reply):
        server = _ClamdServer(reply)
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
        received = self.scan_against(b"stream: OK")
        self.assertEqual(received, self.content)

    def test_malware_verdict_is_distinguished(self):
        with self.assertRaises(MalwareDetectedError):
            self.scan_against(b"stream: Eicar-Test-Signature FOUND")

    def test_ambiguous_notfound_verdict_fails_closed(self):
        with self.assertRaises(ScannerUnavailableError):
            self.scan_against(b"stream: NOTFOUND")

    def test_scanner_error_fails_closed(self):
        with self.assertRaises(ScannerUnavailableError):
            self.scan_against(b"INSTREAM size limit exceeded. ERROR")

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
