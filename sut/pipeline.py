from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from contracts import (
    DiagnosticsSnapshot,
    ErrorEnvelope,
    FailureMode,
    IngestRequest,
    IngestResponse,
    PipelineStage,
    TelemetryRef,
)

from .store import EventStore, InMemoryEventStore, StoreUnavailableError


@dataclass(frozen=True, slots=True)
class PipelineOutcome:
    request: IngestRequest
    normalized_rows: tuple[dict[str, Any], ...]
    enriched_rows: tuple[dict[str, Any], ...]


class MarketingEventPipeline:
    def __init__(
        self,
        store: EventStore | None = None,
        *,
        service_name: str = "marketing-event-sut",
    ) -> None:
        self._store = store or InMemoryEventStore()
        self._service_name = service_name
        self._last_request_id: UUID | None = None
        self._last_request_failure_mode: FailureMode = FailureMode.NONE
        self._last_error: ErrorEnvelope | None = None
        self._last_telemetry: list[TelemetryRef] = []
        self._total_ingested = 0
        self._total_persisted = 0
        self._trace_counter = 0

    @property
    def store(self) -> EventStore:
        return self._store

    def ingest(self, request: IngestRequest) -> IngestResponse:
        self._last_request_id = request.request_id
        self._last_request_failure_mode = request.failure_mode
        self._last_error = None
        completed_at = datetime.now(UTC)
        telemetry: list[TelemetryRef] = []
        try:
            telemetry.append(
                self._telemetry(request.request_id, PipelineStage.INGEST, completed_at)
            )
            outcome = self._transform(request, telemetry)
            persisted = self._persist(outcome, request.failure_mode, telemetry)
            self._total_ingested += len(request.events)
            self._total_persisted += persisted
            self._last_telemetry = telemetry
            return IngestResponse(
                request_id=request.request_id,
                accepted=True,
                processed_events=len(request.events),
                persisted_events=persisted,
                failure_mode=request.failure_mode,
                completed_at=datetime.now(UTC),
                telemetry=tuple(telemetry),
            )
        except StoreUnavailableError as exc:
            error = self._error(
                request.request_id, "store-unavailable", str(exc), retryable=True
            )
            self._last_error = error
            self._last_telemetry = telemetry
            return IngestResponse(
                request_id=request.request_id,
                accepted=False,
                processed_events=len(request.events),
                persisted_events=0,
                failure_mode=request.failure_mode,
                completed_at=datetime.now(UTC),
                telemetry=tuple(telemetry),
                error=error,
            )

    def flush(self) -> int:
        flushed = self._store.flush()
        self._total_persisted += flushed
        return flushed

    def diagnostics(self) -> DiagnosticsSnapshot:
        snapshot = self._store.snapshot()
        return DiagnosticsSnapshot(
            service_name=self._service_name,
            healthy=self._store.available and self._last_error is None,
            database_available=self._store.available,
            pending_writes=snapshot["pending_rows"],
            total_ingested_events=self._total_ingested,
            total_persisted_events=self._total_persisted,
            active_failure_mode=self._last_request_failure_mode,
            last_request_id=self._last_request_id,
            last_error=self._last_error,
            telemetry=tuple(self._last_telemetry),
        )

    def _transform(
        self, request: IngestRequest, telemetry: list[TelemetryRef]
    ) -> PipelineOutcome:
        telemetry.append(
            self._telemetry(
                request.request_id, PipelineStage.NORMALIZE, datetime.now(UTC)
            )
        )
        normalized = tuple(self._normalize_event(event) for event in request.events)
        telemetry.append(
            self._telemetry(request.request_id, PipelineStage.ENRICH, datetime.now(UTC))
        )
        enriched = tuple(self._enrich_event(row) for row in normalized)
        return PipelineOutcome(
            request=request, normalized_rows=normalized, enriched_rows=enriched
        )

    def _persist(
        self,
        outcome: PipelineOutcome,
        failure_mode: FailureMode,
        telemetry: list[TelemetryRef],
    ) -> int:
        telemetry.append(
            self._telemetry(
                outcome.request.request_id, PipelineStage.PERSIST, datetime.now(UTC)
            )
        )
        if failure_mode is FailureMode.MYSQL_UNAVAILABLE:
            self._store.set_available(False)
        if failure_mode is FailureMode.SCHEMA_DRIFT:
            rows = tuple(self._schema_drift(row) for row in outcome.enriched_rows)
        else:
            rows = outcome.enriched_rows
        if failure_mode is FailureMode.DUPLICATE_EVENTS and rows:
            rows = rows + (rows[0],)
        pending = failure_mode is FailureMode.DELAYED_WRITES
        persisted = 0
        for row in rows:
            self._store.write(
                "marketing_events", outcome.request.request_id, row, pending=pending
            )
            persisted += 1
        if not pending:
            telemetry.append(
                self._telemetry(
                    outcome.request.request_id,
                    PipelineStage.COMPLETE,
                    datetime.now(UTC),
                )
            )
        return persisted

    def _normalize_event(self, event: Any) -> dict[str, Any]:
        return {
            "event_id": str(event.event_id),
            "batch_id": str(event.batch_id),
            "sequence_number": event.sequence_number,
            "event_type": event.event_type.value,
            "campaign_id": event.campaign_id.strip().lower(),
            "customer_id": event.customer_id.strip(),
            "occurred_at": event.occurred_at.astimezone(UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "received_at": event.received_at.astimezone(UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "source_system": event.source_system.strip().lower(),
            "channel": event.channel.strip().lower(),
            "attributes": dict(event.attributes),
        }

    def _enrich_event(self, row: dict[str, Any]) -> dict[str, Any]:
        enriched = dict(row)
        enriched["campaign_channel_key"] = f"{row['campaign_id']}:{row['channel']}"
        enriched["event_date"] = row["occurred_at"][:10]
        enriched["day_bucket"] = row["occurred_at"][:13]
        return enriched

    def _schema_drift(self, row: dict[str, Any]) -> dict[str, Any]:
        drifted = dict(row)
        drifted.pop("channel", None)
        drifted["legacy_channel"] = drifted.get("campaign_channel_key", "unknown")
        return drifted

    def _telemetry(
        self, request_id: UUID, stage: PipelineStage, emitted_at: datetime
    ) -> TelemetryRef:
        self._trace_counter += 1
        return TelemetryRef(
            request_id=request_id,
            trace_id=f"trace-{request_id.hex[:8]}",
            span_id=f"span-{self._trace_counter}",
            stage=stage,
            emitted_at=emitted_at,
            labels={"service": self._service_name},
        )

    def _error(
        self, request_id: UUID, code: str, message: str, *, retryable: bool
    ) -> ErrorEnvelope:
        return ErrorEnvelope(
            code=code,
            message=message,
            occurred_at=datetime.now(UTC),
            request_id=request_id,
            retryable=retryable,
            details={"service": self._service_name},
        )
