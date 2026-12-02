from __future__ import annotations

import unittest

from contracts import FailureMode
from sut import InMemoryEventStore, MarketingEventPipeline, build_ingest_request


class MarketingEventPipelineTests(unittest.TestCase):
    def test_ingest_persists_rows(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(seed=7, count=3)

        response = pipeline.ingest(request)

        self.assertTrue(response.accepted)
        self.assertEqual(response.processed_events, 3)
        self.assertEqual(response.persisted_events, 3)
        self.assertEqual(len(pipeline.store.rows()), 3)
        self.assertTrue(
            any(item.stage.value == "complete" for item in response.telemetry)
        )
        self.assertEqual(pipeline.diagnostics().active_failure_mode, FailureMode.NONE)

    def test_schema_drift_changes_persisted_shape(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=8, count=1, failure_mode=FailureMode.SCHEMA_DRIFT
        )

        response = pipeline.ingest(request)
        row = pipeline.store.rows()[0].payload

        self.assertTrue(response.accepted)
        self.assertNotIn("channel", row)
        self.assertIn("legacy_channel", row)

    def test_duplicate_mode_writes_extra_row(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=9, count=2, failure_mode=FailureMode.DUPLICATE_EVENTS
        )

        pipeline.ingest(request)

        self.assertEqual(len(pipeline.store.rows()), 3)

    def test_delayed_writes_keep_rows_pending_until_flush(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=10, count=2, failure_mode=FailureMode.DELAYED_WRITES
        )

        response = pipeline.ingest(request)
        self.assertEqual(response.persisted_events, 2)
        self.assertEqual(pipeline.store.snapshot()["pending_rows"], 2)

        flushed = pipeline.flush()
        self.assertEqual(flushed, 2)
        self.assertEqual(pipeline.store.snapshot()["pending_rows"], 0)
        self.assertEqual(len(pipeline.store.rows()), 2)

    def test_mysql_unavailable_reports_error(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=11, count=1, failure_mode=FailureMode.MYSQL_UNAVAILABLE
        )

        response = pipeline.ingest(request)
        self.assertFalse(response.accepted)
        self.assertIsNotNone(response.error)
        error = response.error
        assert error is not None
        self.assertEqual(error.code, "store-unavailable")
        self.assertEqual(len(pipeline.store.rows()), 0)


if __name__ == "__main__":
    unittest.main()
