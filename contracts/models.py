from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from datetime import UTC, datetime
from enum import Enum
from json import dumps, loads
from typing import Any, Self, cast
from uuid import UUID, uuid4


class _ContractError(ValueError):
    pass


class EventType(str, Enum):
    IMPRESSION = "impression"
    CLICK = "click"
    CONVERSION = "conversion"
    UNSUBSCRIBE = "unsubscribe"


class FailureMode(str, Enum):
    NONE = "none"
    SCHEMA_DRIFT = "schema_drift"
    DUPLICATE_EVENTS = "duplicate_events"
    DELAYED_WRITES = "delayed_writes"
    MYSQL_UNAVAILABLE = "mysql_unavailable"


class PipelineStage(str, Enum):
    INGEST = "ingest"
    NORMALIZE = "normalize"
    ENRICH = "enrich"
    PERSIST = "persist"
    COMPLETE = "complete"


class ValidationStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


class ValidationSuite(str, Enum):
    STATIC_ANALYSIS = "static_analysis"
    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    CONTRACT = "contract"
    INGEST = "ingest"
    RELEASE = "release"


class DiffSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise _ContractError(message)


def _ensure_str(value: Any, field_name: str) -> str:
    _require(isinstance(value, str), f"{field_name} must be a string")
    _require(value.strip() != "", f"{field_name} cannot be empty")
    return value


def _ensure_optional_str(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    return _ensure_str(value, field_name)


def _ensure_int(value: Any, field_name: str, *, minimum: int | None = None) -> int:
    _require(
        isinstance(value, int) and not isinstance(value, bool),
        f"{field_name} must be an integer",
    )
    if minimum is not None:
        _require(value >= minimum, f"{field_name} must be >= {minimum}")
    return value


def _ensure_uuid(value: Any, field_name: str) -> UUID:
    if isinstance(value, UUID):
        return value
    _require(isinstance(value, str), f"{field_name} must be a UUID or UUID string")
    try:
        return UUID(value)
    except ValueError as exc:
        raise _ContractError(f"{field_name} must be a valid UUID") from exc


def _ensure_datetime(value: Any, field_name: str) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value)
        except ValueError as exc:
            raise _ContractError(f"{field_name} must be an ISO-8601 datetime") from exc
    else:
        raise _ContractError(f"{field_name} must be a datetime or ISO-8601 string")
    _require(
        dt.tzinfo is not None and dt.utcoffset() is not None,
        f"{field_name} must be timezone-aware",
    )
    return dt.astimezone(UTC)


def _normalize_mapping(value: Any, field_name: str) -> dict[str, Any]:
    _require(isinstance(value, dict), f"{field_name} must be a mapping/dict")
    return dict(sorted(value.items(), key=lambda item: str(item[0])))


def _serialize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        dt = value.astimezone(UTC)
        return dt.isoformat().replace("+00:00", "Z")
    if is_dataclass(value):
        return cast(Any, value).to_dict()
    if isinstance(value, tuple):
        return [_serialize(item) for item in value]
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _serialize(value[key]) for key in sorted(value, key=str)}
    return value


@dataclass(frozen=True, slots=True)
class ContractModel:
    """Base class for canonical contract models."""

    def to_dict(self) -> dict[str, Any]:
        return {f.name: _serialize(getattr(self, f.name)) for f in fields(self)}

    def to_json(self) -> str:
        return dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, payload: str) -> Self:
        return cls.from_dict(loads(payload))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class MarketingEvent(ContractModel):
    event_id: UUID
    batch_id: UUID
    sequence_number: int
    event_type: EventType
    campaign_id: str
    customer_id: str
    occurred_at: datetime
    received_at: datetime
    source_system: str
    channel: str
    attributes: dict[str, Any] = field(default_factory=dict)
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "attributes", _normalize_mapping(self.attributes, "attributes")
        )
        _require(self.sequence_number >= 0, "sequence_number must be >= 0")
        _ensure_str(self.campaign_id, "campaign_id")
        _ensure_str(self.customer_id, "customer_id")
        _ensure_str(self.source_system, "source_system")
        _ensure_str(self.channel, "channel")
        _ensure_str(self.schema_version, "schema_version")
        _ensure_datetime(self.occurred_at, "occurred_at")
        _ensure_datetime(self.received_at, "received_at")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            event_id=_ensure_uuid(data["event_id"], "event_id"),
            batch_id=_ensure_uuid(data["batch_id"], "batch_id"),
            sequence_number=_ensure_int(
                data["sequence_number"], "sequence_number", minimum=0
            ),
            event_type=EventType(data["event_type"]),
            campaign_id=_ensure_str(data["campaign_id"], "campaign_id"),
            customer_id=_ensure_str(data["customer_id"], "customer_id"),
            occurred_at=_ensure_datetime(data["occurred_at"], "occurred_at"),
            received_at=_ensure_datetime(data["received_at"], "received_at"),
            source_system=_ensure_str(data["source_system"], "source_system"),
            channel=_ensure_str(data["channel"], "channel"),
            attributes=_normalize_mapping(data.get("attributes", {}), "attributes"),
            schema_version=_ensure_str(
                data.get("schema_version", "1.0"), "schema_version"
            ),
        )


@dataclass(frozen=True, slots=True)
class IngestRequest(ContractModel):
    request_id: UUID = field(default_factory=uuid4)
    idempotency_key: str = ""
    source_system: str = ""
    pipeline_version: str = "1.0"
    submitted_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    events: tuple[MarketingEvent, ...] = field(default_factory=tuple)
    failure_mode: FailureMode = FailureMode.NONE
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        object.__setattr__(self, "events", tuple(self.events))
        _ensure_str(self.idempotency_key, "idempotency_key")
        _ensure_str(self.source_system, "source_system")
        _ensure_str(self.pipeline_version, "pipeline_version")
        _ensure_datetime(self.submitted_at, "submitted_at")
        _ensure_str(self.schema_version, "schema_version")
        _require(
            all(isinstance(event, MarketingEvent) for event in self.events),
            "events must contain MarketingEvent items",
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            request_id=_ensure_uuid(data.get("request_id", uuid4()), "request_id"),
            idempotency_key=_ensure_str(data["idempotency_key"], "idempotency_key"),
            source_system=_ensure_str(data["source_system"], "source_system"),
            pipeline_version=_ensure_str(
                data.get("pipeline_version", "1.0"), "pipeline_version"
            ),
            submitted_at=_ensure_datetime(
                data.get("submitted_at", datetime.now(UTC)), "submitted_at"
            ),
            events=tuple(
                MarketingEvent.from_dict(item) for item in data.get("events", [])
            ),
            failure_mode=FailureMode(data.get("failure_mode", FailureMode.NONE.value)),
            schema_version=_ensure_str(
                data.get("schema_version", "1.0"), "schema_version"
            ),
        )


@dataclass(frozen=True, slots=True)
class TelemetryRef(ContractModel):
    request_id: UUID
    trace_id: str
    span_id: str
    stage: PipelineStage
    emitted_at: datetime
    parent_span_id: str | None = None
    labels: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "labels", _normalize_mapping(self.labels, "labels"))
        _ensure_str(self.trace_id, "trace_id")
        _ensure_str(self.span_id, "span_id")
        _ensure_datetime(self.emitted_at, "emitted_at")
        _ensure_optional_str(self.parent_span_id, "parent_span_id")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            request_id=_ensure_uuid(data["request_id"], "request_id"),
            trace_id=_ensure_str(data["trace_id"], "trace_id"),
            span_id=_ensure_str(data["span_id"], "span_id"),
            stage=PipelineStage(data["stage"]),
            emitted_at=_ensure_datetime(data["emitted_at"], "emitted_at"),
            parent_span_id=_ensure_optional_str(
                data.get("parent_span_id"), "parent_span_id"
            ),
            labels=_normalize_mapping(data.get("labels", {}), "labels"),
        )


@dataclass(frozen=True, slots=True)
class ErrorField(ContractModel):
    field: str
    issue: str
    rejected_value: Any | None = None

    def __post_init__(self) -> None:
        _ensure_str(self.field, "field")
        _ensure_str(self.issue, "issue")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            field=_ensure_str(data["field"], "field"),
            issue=_ensure_str(data["issue"], "issue"),
            rejected_value=data.get("rejected_value"),
        )


@dataclass(frozen=True, slots=True)
class ErrorEnvelope(ContractModel):
    code: str
    message: str
    occurred_at: datetime
    request_id: UUID | None = None
    trace_id: str | None = None
    retryable: bool = False
    details: dict[str, Any] = field(default_factory=dict)
    field_errors: tuple[ErrorField, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "details", _normalize_mapping(self.details, "details"))
        object.__setattr__(self, "field_errors", tuple(self.field_errors))
        _ensure_str(self.code, "code")
        _ensure_str(self.message, "message")
        _ensure_datetime(self.occurred_at, "occurred_at")
        _ensure_optional_str(self.trace_id, "trace_id")
        _require(
            all(isinstance(item, ErrorField) for item in self.field_errors),
            "field_errors must contain ErrorField items",
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            code=_ensure_str(data["code"], "code"),
            message=_ensure_str(data["message"], "message"),
            occurred_at=_ensure_datetime(data["occurred_at"], "occurred_at"),
            request_id=_ensure_uuid(data["request_id"], "request_id")
            if data.get("request_id") is not None
            else None,
            trace_id=_ensure_optional_str(data.get("trace_id"), "trace_id"),
            retryable=bool(data.get("retryable", False)),
            details=_normalize_mapping(data.get("details", {}), "details"),
            field_errors=tuple(
                ErrorField.from_dict(item) for item in data.get("field_errors", [])
            ),
        )


@dataclass(frozen=True, slots=True)
class ColumnDiff(ContractModel):
    column_name: str
    baseline_value: Any | None = None
    candidate_value: Any | None = None
    mismatch_count: int = 1
    severity: DiffSeverity = DiffSeverity.ERROR

    def __post_init__(self) -> None:
        _ensure_str(self.column_name, "column_name")
        _ensure_int(self.mismatch_count, "mismatch_count", minimum=0)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            column_name=_ensure_str(data["column_name"], "column_name"),
            baseline_value=data.get("baseline_value"),
            candidate_value=data.get("candidate_value"),
            mismatch_count=_ensure_int(
                data.get("mismatch_count", 1), "mismatch_count", minimum=0
            ),
            severity=DiffSeverity(data.get("severity", DiffSeverity.ERROR.value)),
        )


@dataclass(frozen=True, slots=True)
class MismatchSample(ContractModel):
    key_values: dict[str, Any]
    baseline_row: dict[str, Any]
    candidate_row: dict[str, Any]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "key_values", _normalize_mapping(self.key_values, "key_values")
        )
        object.__setattr__(
            self, "baseline_row", _normalize_mapping(self.baseline_row, "baseline_row")
        )
        object.__setattr__(
            self,
            "candidate_row",
            _normalize_mapping(self.candidate_row, "candidate_row"),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            key_values=_normalize_mapping(data.get("key_values", {}), "key_values"),
            baseline_row=_normalize_mapping(
                data.get("baseline_row", {}), "baseline_row"
            ),
            candidate_row=_normalize_mapping(
                data.get("candidate_row", {}), "candidate_row"
            ),
        )


@dataclass(frozen=True, slots=True)
class DataDiff(ContractModel):
    entity_name: str
    baseline_row_count: int
    candidate_row_count: int
    column_diffs: tuple[ColumnDiff, ...] = field(default_factory=tuple)
    samples: tuple[MismatchSample, ...] = field(default_factory=tuple)
    drilldown_query: str | None = None
    severity: DiffSeverity = DiffSeverity.ERROR
    baseline_snapshot_id: UUID | None = None
    candidate_snapshot_id: UUID | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "column_diffs", tuple(self.column_diffs))
        object.__setattr__(self, "samples", tuple(self.samples))
        _ensure_str(self.entity_name, "entity_name")
        _ensure_int(self.baseline_row_count, "baseline_row_count", minimum=0)
        _ensure_int(self.candidate_row_count, "candidate_row_count", minimum=0)
        _ensure_optional_str(self.drilldown_query, "drilldown_query")
        _require(
            all(isinstance(item, ColumnDiff) for item in self.column_diffs),
            "column_diffs must contain ColumnDiff items",
        )
        _require(
            all(isinstance(item, MismatchSample) for item in self.samples),
            "samples must contain MismatchSample items",
        )

    @property
    def row_delta(self) -> int:
        return self.candidate_row_count - self.baseline_row_count

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            entity_name=_ensure_str(data["entity_name"], "entity_name"),
            baseline_row_count=_ensure_int(
                data["baseline_row_count"], "baseline_row_count", minimum=0
            ),
            candidate_row_count=_ensure_int(
                data["candidate_row_count"], "candidate_row_count", minimum=0
            ),
            column_diffs=tuple(
                ColumnDiff.from_dict(item) for item in data.get("column_diffs", [])
            ),
            samples=tuple(
                MismatchSample.from_dict(item) for item in data.get("samples", [])
            ),
            drilldown_query=_ensure_optional_str(
                data.get("drilldown_query"), "drilldown_query"
            ),
            severity=DiffSeverity(data.get("severity", DiffSeverity.ERROR.value)),
            baseline_snapshot_id=_ensure_uuid(
                data["baseline_snapshot_id"], "baseline_snapshot_id"
            )
            if data.get("baseline_snapshot_id") is not None
            else None,
            candidate_snapshot_id=_ensure_uuid(
                data["candidate_snapshot_id"], "candidate_snapshot_id"
            )
            if data.get("candidate_snapshot_id") is not None
            else None,
        )


@dataclass(frozen=True, slots=True)
class ValidationSummary(ContractModel):
    total_checks: int
    passed_checks: int
    failed_checks: int
    skipped_checks: int = 0

    def __post_init__(self) -> None:
        _ensure_int(self.total_checks, "total_checks", minimum=0)
        _ensure_int(self.passed_checks, "passed_checks", minimum=0)
        _ensure_int(self.failed_checks, "failed_checks", minimum=0)
        _ensure_int(self.skipped_checks, "skipped_checks", minimum=0)
        _require(
            self.total_checks
            >= self.passed_checks + self.failed_checks + self.skipped_checks,
            "total_checks must cover passed + failed + skipped",
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            total_checks=_ensure_int(data["total_checks"], "total_checks", minimum=0),
            passed_checks=_ensure_int(
                data["passed_checks"], "passed_checks", minimum=0
            ),
            failed_checks=_ensure_int(
                data["failed_checks"], "failed_checks", minimum=0
            ),
            skipped_checks=_ensure_int(
                data.get("skipped_checks", 0), "skipped_checks", minimum=0
            ),
        )


@dataclass(frozen=True, slots=True)
class ValidationResult(ContractModel):
    run_id: UUID
    suite_name: str
    suite: ValidationSuite
    status: ValidationStatus
    baseline_version: str
    candidate_version: str
    started_at: datetime
    finished_at: datetime
    summary: ValidationSummary
    diffs: tuple[DataDiff, ...] = field(default_factory=tuple)
    telemetry: tuple[TelemetryRef, ...] = field(default_factory=tuple)
    errors: tuple[ErrorEnvelope, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "diffs", tuple(self.diffs))
        object.__setattr__(self, "telemetry", tuple(self.telemetry))
        object.__setattr__(self, "errors", tuple(self.errors))
        _ensure_str(self.suite_name, "suite_name")
        _ensure_str(self.baseline_version, "baseline_version")
        _ensure_str(self.candidate_version, "candidate_version")
        _ensure_datetime(self.started_at, "started_at")
        _ensure_datetime(self.finished_at, "finished_at")
        _require(
            self.finished_at >= self.started_at, "finished_at must be >= started_at"
        )
        _require(
            isinstance(self.summary, ValidationSummary),
            "summary must be a ValidationSummary",
        )
        _require(
            all(isinstance(item, DataDiff) for item in self.diffs),
            "diffs must contain DataDiff items",
        )
        _require(
            all(isinstance(item, TelemetryRef) for item in self.telemetry),
            "telemetry must contain TelemetryRef items",
        )
        _require(
            all(isinstance(item, ErrorEnvelope) for item in self.errors),
            "errors must contain ErrorEnvelope items",
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            run_id=_ensure_uuid(data["run_id"], "run_id"),
            suite_name=_ensure_str(data["suite_name"], "suite_name"),
            suite=ValidationSuite(data["suite"]),
            status=ValidationStatus(data["status"]),
            baseline_version=_ensure_str(data["baseline_version"], "baseline_version"),
            candidate_version=_ensure_str(
                data["candidate_version"], "candidate_version"
            ),
            started_at=_ensure_datetime(data["started_at"], "started_at"),
            finished_at=_ensure_datetime(data["finished_at"], "finished_at"),
            summary=ValidationSummary.from_dict(data["summary"]),
            diffs=tuple(DataDiff.from_dict(item) for item in data.get("diffs", [])),
            telemetry=tuple(
                TelemetryRef.from_dict(item) for item in data.get("telemetry", [])
            ),
            errors=tuple(
                ErrorEnvelope.from_dict(item) for item in data.get("errors", [])
            ),
        )


@dataclass(frozen=True, slots=True)
class IngestResponse(ContractModel):
    request_id: UUID
    accepted: bool
    processed_events: int
    persisted_events: int
    failure_mode: FailureMode = FailureMode.NONE
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    telemetry: tuple[TelemetryRef, ...] = field(default_factory=tuple)
    error: ErrorEnvelope | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "telemetry", tuple(self.telemetry))
        _ensure_datetime(self.completed_at, "completed_at")
        _ensure_int(self.processed_events, "processed_events", minimum=0)
        _ensure_int(self.persisted_events, "persisted_events", minimum=0)
        _require(
            all(isinstance(item, TelemetryRef) for item in self.telemetry),
            "telemetry must contain TelemetryRef items",
        )
        if self.error is not None:
            _require(
                isinstance(self.error, ErrorEnvelope), "error must be an ErrorEnvelope"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            request_id=_ensure_uuid(data["request_id"], "request_id"),
            accepted=bool(data["accepted"]),
            processed_events=_ensure_int(
                data.get("processed_events", 0), "processed_events", minimum=0
            ),
            persisted_events=_ensure_int(
                data.get("persisted_events", 0), "persisted_events", minimum=0
            ),
            failure_mode=FailureMode(data.get("failure_mode", FailureMode.NONE.value)),
            completed_at=_ensure_datetime(
                data.get("completed_at", datetime.now(UTC)), "completed_at"
            ),
            telemetry=tuple(
                TelemetryRef.from_dict(item) for item in data.get("telemetry", [])
            ),
            error=ErrorEnvelope.from_dict(data["error"])
            if data.get("error") is not None
            else None,
        )


@dataclass(frozen=True, slots=True)
class DiagnosticsSnapshot(ContractModel):
    service_name: str
    healthy: bool
    database_available: bool
    pending_writes: int
    total_ingested_events: int
    total_persisted_events: int
    active_failure_mode: FailureMode = FailureMode.NONE
    last_request_id: UUID | None = None
    last_error: ErrorEnvelope | None = None
    telemetry: tuple[TelemetryRef, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "telemetry", tuple(self.telemetry))
        _ensure_str(self.service_name, "service_name")
        _ensure_int(self.pending_writes, "pending_writes", minimum=0)
        _ensure_int(self.total_ingested_events, "total_ingested_events", minimum=0)
        _ensure_int(self.total_persisted_events, "total_persisted_events", minimum=0)
        _require(
            all(isinstance(item, TelemetryRef) for item in self.telemetry),
            "telemetry must contain TelemetryRef items",
        )
        if self.last_error is not None:
            _require(
                isinstance(self.last_error, ErrorEnvelope),
                "last_error must be an ErrorEnvelope",
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        return cls(
            service_name=_ensure_str(data["service_name"], "service_name"),
            healthy=bool(data["healthy"]),
            database_available=bool(data["database_available"]),
            pending_writes=_ensure_int(
                data.get("pending_writes", 0), "pending_writes", minimum=0
            ),
            total_ingested_events=_ensure_int(
                data.get("total_ingested_events", 0), "total_ingested_events", minimum=0
            ),
            total_persisted_events=_ensure_int(
                data.get("total_persisted_events", 0),
                "total_persisted_events",
                minimum=0,
            ),
            active_failure_mode=FailureMode(
                data.get("active_failure_mode", FailureMode.NONE.value)
            ),
            last_request_id=_ensure_uuid(data["last_request_id"], "last_request_id")
            if data.get("last_request_id") is not None
            else None,
            last_error=ErrorEnvelope.from_dict(data["last_error"])
            if data.get("last_error") is not None
            else None,
            telemetry=tuple(
                TelemetryRef.from_dict(item) for item in data.get("telemetry", [])
            ),
        )
