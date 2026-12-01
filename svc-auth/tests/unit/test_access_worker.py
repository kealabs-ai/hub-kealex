import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

SERVICE_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE_ROOT))
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-secret")
os.environ.setdefault("KEALEX_ASAAS_BASE_URL", "https://api-sandbox.asaas.com/v3")
os.environ.setdefault("KEALEX_DATABASE_URL", "sqlite://")

from app.infrastructure.messaging.access_worker import main


class _StopWorker(Exception):
    pass


class _Connection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def channel(self):
        raise _StopWorker


class AccessWorkerConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_does_not_fail_fast_on_initial_broker_unavailability(self):
        with patch.dict(os.environ, {
            "KEALEX_RABBITMQ_HOST": "rabbitmq",
            "KEALEX_RABBITMQ_USER": "test",
            "KEALEX_RABBITMQ_PASSWORD": "test",
        }):
            with patch(
                "app.infrastructure.messaging.access_worker.aio_pika.connect_robust",
                new=AsyncMock(return_value=_Connection()),
            ) as connect:
                with self.assertRaises(_StopWorker):
                    await main()

        self.assertEqual(connect.await_args.kwargs["fail_fast"], "0")


if __name__ == "__main__":
    unittest.main()
