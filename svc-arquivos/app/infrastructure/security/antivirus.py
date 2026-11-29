from __future__ import annotations

import socket
import struct
from pathlib import Path


class MalwareDetectedError(Exception):
    """Raised when the scanner explicitly identifies malware."""


class ScannerUnavailableError(Exception):
    """Raised when the scanner cannot provide a clean verdict."""


def scan_file(
    path: Path,
    host: str,
    port: int = 3310,
    timeout: float = 120.0,
    chunk_size: int = 1024 * 1024,
) -> None:
    """Stream a staged file to clamd and fail closed unless it returns a clean verdict."""
    if not host.strip():
        raise ScannerUnavailableError("Antimalware scanner is not configured")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or not 1 <= chunk_size <= 0xFFFFFFFF:
        raise ScannerUnavailableError("Antimalware scanner chunk size is invalid")

    try:
        with socket.create_connection((host, port), timeout=timeout) as connection:
            connection.settimeout(timeout)
            connection.sendall(b"zINSTREAM\0")
            with path.open("rb") as sample:
                while chunk := sample.read(chunk_size):
                    connection.sendall(struct.pack(">I", len(chunk)))
                    connection.sendall(chunk)
            connection.sendall(struct.pack(">I", 0))

            response = bytearray()
            while b"\0" not in response:
                chunk = connection.recv(1024)
                if not chunk:
                    break
                response.extend(chunk)
                if len(response) > 8192:
                    raise ScannerUnavailableError("Antimalware scanner returned an invalid response")
    except MalwareDetectedError:
        raise
    except ScannerUnavailableError:
        raise
    except (OSError, TimeoutError, ValueError, struct.error):
        raise ScannerUnavailableError("Antimalware scanner is unavailable") from None

    verdict = bytes(response).split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    if verdict.endswith(": OK"):
        return
    if verdict.endswith(" FOUND"):
        raise MalwareDetectedError("Antimalware scanner detected malicious content")
    raise ScannerUnavailableError("Antimalware scanner did not return a clean verdict")
