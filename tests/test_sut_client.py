from __future__ import annotations

import threading
import time
import unittest

from contracts import FailureMode
from sut import (
    InMemoryEventStore,
    MarketingEventPipeline,
    SutApiClient,
    build_ingest_request,
    create_server,
)


class SutApiClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pipeline = MarketingEventPipeline(InMemoryEventStore())
        self.server = create_server("127.0.0.1", 0, self.pipeline)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.05)
        self.client = SutApiClient(f"http://127.0.0.1:{self.server.server_port}")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)

    def test_client_health(self) -> None:
        health = self.client.health()
        self.assertEqual(health["status"], "ok")

    def test_client_ingest(self) -> None:
        response = self.client.ingest(
            build_ingest_request(seed=41, count=1, failure_mode=FailureMode.NONE)
        )
        self.assertTrue(response.accepted)
        self.assertEqual(response.processed_events, 1)


if __name__ == "__main__":
    unittest.main()
