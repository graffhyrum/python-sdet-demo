from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from contracts import (
    DataDiff,
    DiagnosticsSnapshot,
    FailureMode,
    IngestRequest,
    IngestResponse,
    ValidationResult,
    ValidationStatus,
    ValidationSuite,
)
from harness import ValidationHarness
from sut import SutApiClient, build_ingest_request

from .runtime import SutRuntime


@dataclass(slots=True)
class DemoState:
    started: bool = False
    sut_runtime: SutRuntime | None = None
    sut_client: SutApiClient | None = None
    harness: ValidationHarness | None = None
    seed_request: IngestRequest | None = None
    latest_ingest: IngestResponse | None = None
    latest_result: ValidationResult | None = None
    latest_diagnostics: DiagnosticsSnapshot | None = None
    logs: list[str] = field(default_factory=list)
    metrics: dict[str, int] = field(
        default_factory=lambda: {"starts": 0, "stops": 0, "seeds": 0, "runs": 0}
    )

    def start(self) -> None:
        if self.started:
            return
        self.sut_runtime = SutRuntime.start()
        self.sut_client = self.sut_runtime.client()
        self.harness = ValidationHarness()
        self.started = True
        self.metrics["starts"] += 1
        self._log(f"system started at {self.sut_runtime.base_url}")
        self._refresh_diagnostics()

    def stop(self) -> None:
        if not self.started:
            return
        if self.sut_runtime is not None:
            self.sut_runtime.stop()
        self.started = False
        self.sut_runtime = None
        self.sut_client = None
        self.harness = None
        self.latest_ingest = None
        self.latest_diagnostics = None
        self.metrics["stops"] += 1
        self._log("system stopped")

    def seed(
        self,
        *,
        seed: int = 1,
        count: int = 3,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> IngestRequest:
        self._ensure_started()
        self.seed_request = build_ingest_request(
            seed=seed, count=count, failure_mode=failure_mode
        )
        self.metrics["seeds"] += 1
        self._log(
            f"seeded fixture seed={seed} count={count} failure_mode={failure_mode.value}"
        )
        return self.seed_request

    def run_suite(
        self,
        suite: ValidationSuite,
        *,
        seed: int | None = None,
        count: int | None = None,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ValidationResult | IngestResponse:
        self._ensure_started()
        assert self.harness is not None
        assert self.sut_client is not None
        self.metrics["runs"] += 1
        if suite is ValidationSuite.RELEASE:
            result = self.harness.run_release_validation(
                seed=seed or 1, count=count or 3, failure_mode=failure_mode
            )
            self.latest_result = result
            self._log(f"release validation {result.status.value}")
            self._refresh_diagnostics()
            return result
        if suite is ValidationSuite.CONTRACT:
            request = self.seed_request or build_ingest_request(
                seed=seed or 1, count=count or 3, failure_mode=failure_mode
            )
            self.harness.validate_contracts(request)
            result = ValidationResult(
                run_id=uuid4(),
                suite_name="contract-check",
                suite=suite,
                status=ValidationStatus.PASS,
                baseline_version=self.harness.baseline_version,
                candidate_version=self.harness.candidate_version,
                started_at=datetime.now(UTC),
                finished_at=datetime.now(UTC),
                summary=self._summary_for_pass(),
                diffs=(),
                telemetry=(),
                errors=(),
            )
            self.latest_result = result
            self._log("contract validation pass")
            self._refresh_diagnostics()
            return result
        request = self.seed_request or build_ingest_request(
            seed=seed or 1, count=count or 3, failure_mode=failure_mode
        )
        response = self.sut_client.ingest(request)
        self.latest_ingest = response
        self._log(f"ingest {response.accepted} processed={response.processed_events}")
        self._refresh_diagnostics()
        return response

    def latest_diff(self) -> DataDiff | None:
        if self.latest_result and self.latest_result.diffs:
            return self.latest_result.diffs[0]
        return None

    def summary(self) -> dict[str, Any]:
        diagnostics = self.latest_diagnostics or self._refresh_diagnostics()
        result = self.latest_result
        ingest = self.latest_ingest
        diff = self.latest_diff()
        return {
            "started": self.started,
            "sut_base_url": None
            if self.sut_runtime is None
            else self.sut_runtime.base_url,
            "logs": list(self.logs[-20:]),
            "metrics": dict(self.metrics),
            "diagnostics": None if diagnostics is None else diagnostics.to_dict(),
            "latest_result": None if result is None else result.to_dict(),
            "latest_ingest": None if ingest is None else ingest.to_dict(),
            "latest_diff": None if diff is None else diff.to_dict(),
            "seed_request": None
            if self.seed_request is None
            else self.seed_request.to_dict(),
        }

    def _refresh_diagnostics(self) -> DiagnosticsSnapshot | None:
        if self.sut_client is None:
            self.latest_diagnostics = None
            return None
        diagnostics = self.sut_client.diagnostics()
        self.latest_diagnostics = DiagnosticsSnapshot.from_dict(diagnostics)
        return self.latest_diagnostics

    def _ensure_started(self) -> None:
        if (
            not self.started
            or self.sut_runtime is None
            or self.sut_client is None
            or self.harness is None
        ):
            raise RuntimeError("system not started")

    def _summary_for_pass(self) -> Any:
        from contracts import ValidationSummary

        return ValidationSummary(total_checks=3, passed_checks=3, failed_checks=0)

    def _log(self, message: str) -> None:
        self.logs.append(
            f"{datetime.now(UTC).isoformat().replace('+00:00', 'Z')} {message}"
        )
