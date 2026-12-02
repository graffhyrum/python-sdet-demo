from __future__ import annotations

import json
import threading
import time
import unittest
from http.client import HTTPConnection

from gui import DemoState
from gui.server import create_server


class GuiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = DemoState()
        self.state.start()
        self.server = create_server("127.0.0.1", 0, self.state)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.05)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)

    def _request(
        self,
        method: str,
        path: str,
        body: str = "",
        headers: dict[str, str] | None = None,
    ):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        payload = response.read().decode()
        conn.close()
        return response.status, payload, dict(response.getheaders())

    def test_home_page_renders(self) -> None:
        status, body, _ = self._request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn("Marketing Event Validation Platform", body)

    def test_seed_and_run_release_suite(self) -> None:
        status, body, _ = self._request(
            "POST",
            "/seed",
            body="seed=2&count=2",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(status, 200)
        self.assertIn("Seed fixture loaded", body)

        status, body, _ = self._request(
            "POST",
            "/run",
            body="suite=release&seed=2&count=2",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        self.assertEqual(status, 200)
        self.assertIn("Suite result: pass", body)
        self.assertIn("Latest Result", body)
        self.assertIn('"status": "pass"', body)
        self.assertIn('method="post" action="/run"', body)
        self.assertNotIn('data-action="/run"', body)
        self.assertNotIn('button type="button"', body)

    def test_api_state_returns_json(self) -> None:
        status, payload, _ = self._request("GET", "/api/state")

        self.assertEqual(status, 200)
        state = json.loads(payload)
        self.assertIn("metrics", state)
        self.assertIn("logs", state)


if __name__ == "__main__":
    unittest.main()
