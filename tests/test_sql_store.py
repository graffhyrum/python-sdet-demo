from __future__ import annotations

import sqlite3
import unittest

from sut import DbApiEventStore, MarketingEventPipeline, build_ingest_request


class SqlStoreTests(unittest.TestCase):
    def test_dbapi_store_supports_pending_and_flush(self) -> None:
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        store = DbApiEventStore(conn)

        row = store.write(
            "marketing_events",
            build_ingest_request(seed=21, count=0).request_id,
            {"event_id": "1"},
            pending=True,
        )

        self.assertEqual(store.snapshot()["pending_rows"], 1)
        self.assertEqual(len(store.rows()), 1)
        self.assertEqual(row.payload["event_id"], "1")

        flushed = store.flush()
        self.assertEqual(flushed, 1)
        self.assertEqual(store.snapshot()["pending_rows"], 0)
        self.assertEqual(store.snapshot()["committed_rows"], 1)

    def test_pipeline_works_with_sql_store(self) -> None:
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        store = DbApiEventStore(conn)
        pipeline = MarketingEventPipeline(store)

        response = pipeline.ingest(build_ingest_request(seed=22, count=2))

        self.assertTrue(response.accepted)
        self.assertEqual(response.persisted_events, 2)
        self.assertEqual(len(store.rows()), 2)


if __name__ == "__main__":
    unittest.main()
