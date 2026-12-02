from __future__ import annotations

import unittest
from datetime import UTC, datetime
from uuid import UUID

from contracts import (
    ColumnDiff,
    DataDiff,
    DiagnosticsSnapshot,
    ErrorEnvelope,
    ErrorField,
    EventType,
    FailureMode,
    IngestRequest,
    IngestResponse,
    MarketingEvent,
    MismatchSample,
    PipelineStage,
    TelemetryRef,
    ValidationResult,
    ValidationStatus,
    ValidationSuite,
    ValidationSummary,
)


class ContractModelTests(unittest.TestCase):
    def test_marketing_event_round_trip(self) -> None:
        event = MarketingEvent(
            event_id=UUID("11111111-1111-1111-1111-111111111111"),
            batch_id=UUID("22222222-2222-2222-2222-222222222222"),
            sequence_number=1,
            event_type=EventType.CLICK,
            campaign_id="cmp-001",
            customer_id="cust-001",
            occurred_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
            received_at=datetime(2026, 1, 1, 12, 0, 1, tzinfo=UTC),
            source_system="ads-api",
            channel="email",
            attributes={"region": "us-east-1"},
        )

        restored = MarketingEvent.from_dict(event.to_dict())
        self.assertEqual(restored, event)

    def test_ingest_request_allows_zero_events(self) -> None:
        request = IngestRequest(
            request_id=UUID("33333333-3333-3333-3333-333333333333"),
            idempotency_key="idem-001",
            source_system="gui",
            pipeline_version="1.0",
            submitted_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
            events=(),
            failure_mode=FailureMode.NONE,
        )

        self.assertEqual(request.to_dict()["events"], [])

    def test_ingest_response_round_trip(self) -> None:
        response = IngestResponse(
            request_id=UUID("66666666-6666-6666-6666-666666666666"),
            accepted=True,
            processed_events=2,
            persisted_events=2,
            telemetry=(
                TelemetryRef(
                    request_id=UUID("66666666-6666-6666-6666-666666666666"),
                    trace_id="trace-1",
                    span_id="span-1",
                    stage=PipelineStage.INGEST,
                    emitted_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
                ),
            ),
        )

        self.assertEqual(IngestResponse.from_dict(response.to_dict()), response)

    def test_diagnostics_snapshot_round_trip(self) -> None:
        snapshot = DiagnosticsSnapshot(
            service_name="marketing-event-sut",
            healthy=True,
            database_available=True,
            pending_writes=0,
            total_ingested_events=2,
            total_persisted_events=2,
        )

        self.assertEqual(DiagnosticsSnapshot.from_dict(snapshot.to_dict()), snapshot)

    def test_validation_result_serialization(self) -> None:
        diff = DataDiff(
            entity_name="marketing_events",
            baseline_row_count=10,
            candidate_row_count=11,
            column_diffs=(
                ColumnDiff(
                    column_name="customer_id", baseline_value="a", candidate_value="b"
                ),
            ),
            samples=(
                MismatchSample(
                    key_values={"event_id": "1"},
                    baseline_row={"customer_id": "a"},
                    candidate_row={"customer_id": "b"},
                ),
            ),
            drilldown_query="select * from marketing_events where event_id = '1'",
        )
        telemetry = TelemetryRef(
            request_id=UUID("44444444-4444-4444-4444-444444444444"),
            trace_id="trace-1",
            span_id="span-1",
            stage=PipelineStage.COMPLETE,
            emitted_at=datetime(2026, 1, 1, 12, 1, tzinfo=UTC),
        )
        result = ValidationResult(
            run_id=UUID("55555555-5555-5555-5555-555555555555"),
            suite_name="release-smoke",
            suite=ValidationSuite.RELEASE,
            status=ValidationStatus.FAIL,
            baseline_version="1.0.0",
            candidate_version="1.1.0",
            started_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
            finished_at=datetime(2026, 1, 1, 12, 5, tzinfo=UTC),
            summary=ValidationSummary(total_checks=3, passed_checks=2, failed_checks=1),
            diffs=(diff,),
            telemetry=(telemetry,),
            errors=(
                ErrorEnvelope(
                    code="data-diff",
                    message="row count changed",
                    occurred_at=datetime(2026, 1, 1, 12, 5, tzinfo=UTC),
                    field_errors=(ErrorField(field="row_count", issue="mismatch"),),
                ),
            ),
        )

        restored = ValidationResult.from_dict(result.to_dict())
        self.assertEqual(restored, result)
        self.assertEqual(restored.diffs[0].row_delta, 1)


if __name__ == "__main__":
    unittest.main()
