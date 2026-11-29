import asyncio
import hashlib
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

try:
    import aiofiles  # noqa: F401
except ModuleNotFoundError:
    aiofiles_stub = types.ModuleType("aiofiles")
    def _unexpected_open(*args, **kwargs):
        raise AssertionError("test must provide its own temporary-file writer")
    aiofiles_stub.open = _unexpected_open
    sys.modules["aiofiles"] = aiofiles_stub

from fastapi import HTTPException
from app.application.use_cases import repository_scanner as scanner


class AsyncTemporaryWriter:
    def __init__(self, path, mode):
        self.handle = open(path, mode)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self.handle.close()

    async def write(self, chunk):
        self.handle.write(chunk)


class FakeUpload:
    filename = "..\\..\\outside.txt"
    content_type = "text/plain"

    def __init__(self, data):
        self.data = data
        self.offset = 0

    async def read(self, size):
        chunk = self.data[self.offset:self.offset + size]
        self.offset += len(chunk)
        return chunk


class RepositoryUploadSafetyTests(unittest.TestCase):
    def test_upload_uses_opaque_path_and_hashes_bounded_stream(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = Mock()
            content = b"private document bytes"
            upload = FakeUpload(content)
            with patch.object(scanner, "STORAGE_PATH", temp_dir), patch.object(
                scanner, "KEALEX_CLAMD_HOST", "clamav-test"
            ), patch.object(scanner, "scan_file", return_value=None) as scan, patch.object(
                scanner.aiofiles, "open", side_effect=AsyncTemporaryWriter
            ):
                row = asyncio.run(scanner.save_uploaded_file("repo-a", upload, "tenant-a", db))
                scan.assert_called_once()

            root = Path(temp_dir).resolve()
            saved_path = (root / row.caminho).resolve()
            self.assertTrue(saved_path.is_relative_to(root))
            self.assertEqual(saved_path.read_bytes(), content)
            self.assertEqual(row.nome, "outside.txt")
            self.assertEqual(row.tamanho_bytes, len(content))
            self.assertEqual(row.hash_arquivo, hashlib.sha256(content).hexdigest())
            self.assertNotIn("..", row.caminho)
            self.assertNotEqual(saved_path.name, row.nome)
            db.add.assert_called_once_with(row)
            db.commit.assert_called_once_with()

    def test_oversized_upload_removes_partial_bytes_and_skips_database_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = Mock()
            upload = FakeUpload(b"123456")
            with patch.object(scanner, "STORAGE_PATH", temp_dir), patch.object(scanner, "MAX_UPLOAD_BYTES", 5), patch.object(
                scanner.aiofiles, "open", side_effect=AsyncTemporaryWriter
            ):
                with self.assertRaises(HTTPException) as error:
                    asyncio.run(scanner.save_uploaded_file("repo-a", upload, "tenant-a", db))
            self.assertEqual(error.exception.status_code, 413)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])
            db.add.assert_not_called()
            db.commit.assert_not_called()

    def test_database_commit_failure_removes_written_bytes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = Mock()
            db.commit.side_effect = RuntimeError("synthetic commit failure")
            upload = FakeUpload(b"document")
            with patch.object(scanner, "STORAGE_PATH", temp_dir), patch.object(
                scanner, "KEALEX_CLAMD_HOST", "clamav-test"
            ), patch.object(scanner, "scan_file", return_value=None), patch.object(
                scanner.aiofiles, "open", side_effect=AsyncTemporaryWriter
            ):
                with self.assertRaisesRegex(RuntimeError, "synthetic commit failure"):
                    asyncio.run(scanner.save_uploaded_file("repo-a", upload, "tenant-a", db))
            self.assertEqual(list(Path(temp_dir).iterdir()), [])
            db.rollback.assert_called_once_with()
            db.refresh.assert_not_called()

    def test_malware_verdict_removes_staged_bytes_before_database_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = Mock()
            with patch.object(scanner, "STORAGE_PATH", temp_dir), patch.object(
                scanner, "KEALEX_CLAMD_HOST", "clamav-test"
            ), patch.object(
                scanner, "scan_file", side_effect=scanner.MalwareDetectedError("malware")
            ), patch.object(scanner.aiofiles, "open", side_effect=AsyncTemporaryWriter):
                with self.assertRaises(HTTPException) as error:
                    asyncio.run(scanner.save_uploaded_file("repo-a", FakeUpload(b"infected"), "tenant-a", db))
            self.assertEqual(error.exception.status_code, 422)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])
            db.add.assert_not_called()
            db.commit.assert_not_called()

    def test_unavailable_scanner_fails_closed_and_removes_staged_bytes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = Mock()
            with patch.object(scanner, "STORAGE_PATH", temp_dir), patch.object(
                scanner, "KEALEX_CLAMD_HOST", ""
            ), patch.object(
                scanner, "scan_file", side_effect=scanner.ScannerUnavailableError("not configured")
            ), patch.object(scanner.aiofiles, "open", side_effect=AsyncTemporaryWriter):
                with self.assertRaises(HTTPException) as error:
                    asyncio.run(scanner.save_uploaded_file("repo-a", FakeUpload(b"document"), "tenant-a", db))
            self.assertEqual(error.exception.status_code, 503)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])
            db.add.assert_not_called()
            db.commit.assert_not_called()

    def test_empty_filename_is_rejected_before_reading_or_writing(self):
        class EmptyNameUpload(FakeUpload):
            filename = "../../.."

        with tempfile.TemporaryDirectory() as temp_dir:
            upload = EmptyNameUpload(b"x")
            with patch.object(scanner, "STORAGE_PATH", temp_dir):
                with self.assertRaises(HTTPException) as error:
                    asyncio.run(scanner.save_uploaded_file("repo-a", upload, "tenant-a", Mock()))
            self.assertEqual(error.exception.status_code, 400)
            self.assertEqual(upload.offset, 0)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
