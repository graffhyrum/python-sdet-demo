from __future__ import annotations

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import Any
from uuid import UUID

from contracts import FailureMode
from sut import (
    InMemoryEventStore,
    MarketingEventPipeline,
    StoredRow,
    StoreUnavailableError,
    build_ingest_request,
)


class GatedFailingEventStore(InMemoryEventStore):
    def __init__(self, blocked_request_id: UUID) -> None:
        super().__init__()
        self.blocked_request_id = blocked_request_id
        self.blocked_write_started = Event()
        self.release_blocked_write = Event()

    def write(
        self,
        table_name: str,
        request_id: UUID,
        payload: dict[str, Any],
        *,
        pending: bool = False,
    ) -> StoredRow:
        if request_id == self.blocked_request_id:
            self.blocked_write_started.set()
            if not self.release_blocked_write.wait(timeout=2):
                raise TimeoutError("blocked write was not released")
            raise StoreUnavailableError("controlled store failure")
        return super().write(table_name, request_id, payload, pending=pending)


class MarketingEventPipelineTests(unittest.TestCase):
    def test_concurrent_ingests_publish_matching_diagnostics(self) -> None:
        failed_request = build_ingest_request(
            seed=15, count=1, failure_mode=FailureMode.SCHEMA_DRIFT
        )
        accepted_request = build_ingest_request(seed=16, count=1)
        store = GatedFailingEventStore(failed_request.request_id)
        pipeline = MarketingEventPipeline(store)

        with ThreadPoolExecutor(max_workers=2) as executor:
            failed_future = executor.submit(pipeline.ingest, failed_request)
            try:
                self.assertTrue(store.blocked_write_started.wait(timeout=2))
                accepted_response = executor.submit(
                    pipeline.ingest, accepted_request
                ).result(timeout=2)
            finally:
                store.release_blocked_write.set()
            failed_response = failed_future.result(timeout=2)

        diagnostics = pipeline.diagnostics()

        self.assertTrue(accepted_response.accepted)
        self.assertFalse(failed_response.accepted)
        self.assertEqual(diagnostics.last_request_id, failed_request.request_id)
        self.assertEqual(diagnostics.active_failure_mode, FailureMode.SCHEMA_DRIFT)
        self.assertIsNotNone(diagnostics.last_error)
        assert diagnostics.last_error is not None
        self.assertEqual(diagnostics.last_error.request_id, failed_request.request_id)
        self.assertTrue(diagnostics.telemetry)
        self.assertEqual(
            {item.request_id for item in diagnostics.telemetry},
            {failed_request.request_id},
        )
        self.assertEqual(diagnostics.total_ingested_events, 1)
        self.assertEqual(diagnostics.total_persisted_events, 1)

    def test_rows_for_request_returns_only_matching_payloads(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        first_request = build_ingest_request(seed=17, count=1)
        second_request = build_ingest_request(seed=18, count=2)

        pipeline.ingest(first_request)
        pipeline.ingest(second_request)

        first_rows = pipeline.rows_for_request(first_request.request_id)
        second_rows = pipeline.rows_for_request(second_request.request_id)

        self.assertEqual(len(first_rows), 1)
        self.assertEqual(len(second_rows), 2)
        self.assertEqual(
            {row["event_id"] for row in first_rows},
            {str(event.event_id) for event in first_request.events},
        )

    def test_ingest_persists_rows(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(seed=7, count=3)

        response = pipeline.ingest(request)

        self.assertTrue(response.accepted)
        self.assertEqual(response.processed_events, 3)
        self.assertEqual(response.persisted_events, 3)
        self.assertEqual(len(pipeline.rows_for_request(request.request_id)), 3)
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
        row = pipeline.rows_for_request(request.request_id)[0]

        self.assertTrue(response.accepted)
        self.assertNotIn("channel", row)
        self.assertIn("legacy_channel", row)

    def test_duplicate_mode_writes_extra_row(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=9, count=2, failure_mode=FailureMode.DUPLICATE_EVENTS
        )

        pipeline.ingest(request)

        self.assertEqual(len(pipeline.rows_for_request(request.request_id)), 3)

    def test_delayed_writes_keep_rows_pending_until_flush(self) -> None:
        pipeline = MarketingEventPipeline(InMemoryEventStore())
        request = build_ingest_request(
            seed=10, count=2, failure_mode=FailureMode.DELAYED_WRITES
        )

        response = pipeline.ingest(request)
        self.assertEqual(response.persisted_events, 2)
        self.assertEqual(pipeline.diagnostics().pending_writes, 2)

        flushed = pipeline.flush()
        self.assertEqual(flushed, 2)
        self.assertEqual(pipeline.diagnostics().pending_writes, 0)
        self.assertEqual(len(pipeline.rows_for_request(request.request_id)), 2)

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
        self.assertEqual(len(pipeline.rows_for_request(request.request_id)), 0)


if __name__ == "__main__":
    unittest.main()
