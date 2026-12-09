from __future__ import annotations

import json
import threading
import time
import unittest
from http.client import HTTPConnection

from contracts import FailureMode
from sut import (
    InMemoryEventStore,
    MarketingEventPipeline,
    build_ingest_request,
    create_server,
)


class SutApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pipeline = MarketingEventPipeline(InMemoryEventStore())
        self.server = create_server("127.0.0.1", 0, self.pipeline)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.05)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)

    def _request(self, method: str, path: str, body: str = ""):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {"Content-Type": "application/json"} if body else {}
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        payload = response.read().decode()
        conn.close()
        return response.status, payload

    def test_health_and_diagnostics(self) -> None:
        status, payload = self._request("GET", "/health")
        self.assertEqual(status, 200)
        health = json.loads(payload)
        self.assertEqual(health["status"], "ok")

        status, payload = self._request("GET", "/diagnostics")
        self.assertEqual(status, 200)
        diagnostics = json.loads(payload)
        self.assertEqual(diagnostics["service_name"], "marketing-event-sut")

    def test_ingest_and_flush(self) -> None:
        request = build_ingest_request(
            seed=31, count=2, failure_mode=FailureMode.DELAYED_WRITES
        )
        status, payload = self._request("POST", "/ingest", body=request.to_json())
        self.assertEqual(status, 200)
        response = json.loads(payload)
        self.assertTrue(response["accepted"])

        status, payload = self._request("GET", "/diagnostics")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload)["pending_writes"], 2)

        status, payload = self._request("POST", "/flush")
        self.assertEqual(status, 200)
        flushed = json.loads(payload)
        self.assertEqual(flushed["flushed"], 2)

        status, payload = self._request("GET", "/diagnostics")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(payload)["pending_writes"], 0)

    def test_invalid_ingest_returns_error(self) -> None:
        status, payload = self._request("POST", "/ingest", body="{}")
        self.assertEqual(status, 400)
        error = json.loads(payload)
        self.assertEqual(error["code"], "invalid-request")


if __name__ == "__main__":
    unittest.main()
