from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from threading import Lock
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


@dataclass(frozen=True, slots=True)
class _PipelineState:
    last_request_id: UUID | None = None
    active_failure_mode: FailureMode = FailureMode.NONE
    last_error: ErrorEnvelope | None = None
    telemetry: tuple[TelemetryRef, ...] = ()
    total_ingested_events: int = 0
    total_persisted_events: int = 0


class MarketingEventPipeline:
    def __init__(
        self,
        store: EventStore | None = None,
        *,
        service_name: str = "marketing-event-sut",
    ) -> None:
        self._store = store or InMemoryEventStore()
        self._service_name = service_name
        self._state = _PipelineState()
        self._state_lock = Lock()
        self._trace_counter = 0

    def ingest(self, request: IngestRequest) -> IngestResponse:
        completed_at = datetime.now(UTC)
        telemetry: list[TelemetryRef] = []
        try:
            telemetry.append(
                self._telemetry(request.request_id, PipelineStage.INGEST, completed_at)
            )
            outcome = self._transform(request, telemetry)
            persisted = self._persist(outcome, request.failure_mode, telemetry)
            response = IngestResponse(
                request_id=request.request_id,
                accepted=True,
                processed_events=len(request.events),
                persisted_events=persisted,
                failure_mode=request.failure_mode,
                completed_at=datetime.now(UTC),
                telemetry=tuple(telemetry),
            )
            self._publish(response)
            return response
        except StoreUnavailableError as exc:
            error = self._error(
                request.request_id, "store-unavailable", str(exc), retryable=True
            )
            response = IngestResponse(
                request_id=request.request_id,
                accepted=False,
                processed_events=len(request.events),
                persisted_events=0,
                failure_mode=request.failure_mode,
                completed_at=datetime.now(UTC),
                telemetry=tuple(telemetry),
                error=error,
            )
            self._publish(response)
            return response

    def _publish(self, response: IngestResponse) -> None:
        with self._state_lock:
            state = self._state
            self._state = _PipelineState(
                last_request_id=response.request_id,
                active_failure_mode=response.failure_mode,
                last_error=response.error,
                telemetry=response.telemetry,
                total_ingested_events=state.total_ingested_events
                + (response.processed_events if response.accepted else 0),
                total_persisted_events=(
                    state.total_persisted_events + response.persisted_events
                ),
            )

    def flush(self) -> int:
        flushed = self._store.flush()
        with self._state_lock:
            state = self._state
            self._state = replace(
                state, total_persisted_events=state.total_persisted_events + flushed
            )
        return flushed

    def rows_for_request(self, request_id: UUID) -> tuple[dict[str, Any], ...]:
        return tuple(
            dict(row.payload)
            for row in self._store.rows()
            if row.request_id == request_id
        )

    def diagnostics(self) -> DiagnosticsSnapshot:
        with self._state_lock:
            state = self._state
        snapshot = self._store.snapshot()
        database_available = bool(snapshot["available"])
        return DiagnosticsSnapshot(
            service_name=self._service_name,
            healthy=database_available and state.last_error is None,
            database_available=database_available,
            pending_writes=snapshot["pending_rows"],
            total_ingested_events=state.total_ingested_events,
            total_persisted_events=state.total_persisted_events,
            active_failure_mode=state.active_failure_mode,
            last_request_id=state.last_request_id,
            last_error=state.last_error,
            telemetry=state.telemetry,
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
        with self._state_lock:
            self._trace_counter += 1
            span_id = f"span-{self._trace_counter}"
        return TelemetryRef(
            request_id=request_id,
            trace_id=f"trace-{request_id.hex[:8]}",
            span_id=span_id,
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
