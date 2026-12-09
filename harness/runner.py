from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from contracts import (
    FailureMode,
    IngestRequest,
    ValidationResult,
    ValidationStatus,
    ValidationSuite,
    ValidationSummary,
)
from sut import MarketingEventPipeline, build_ingest_request

from .diff import compare_rows


@dataclass(frozen=True, slots=True)
class SuiteContext:
    suite: ValidationSuite
    suite_name: str
    baseline_version: str
    candidate_version: str
    request: IngestRequest


class ValidationHarness:
    def __init__(
        self, *, baseline_version: str = "1.0.0", candidate_version: str = "1.1.0"
    ) -> None:
        self.baseline_version = baseline_version
        self.candidate_version = candidate_version

    def validate_contracts(self, request: IngestRequest) -> None:
        round_tripped = IngestRequest.from_dict(request.to_dict())
        if round_tripped != request:
            raise AssertionError("contract round-trip failed")

    def run_release_validation(
        self,
        *,
        seed: int,
        count: int,
        failure_mode: FailureMode = FailureMode.NONE,
        suite_name: str = "release-smoke",
    ) -> ValidationResult:
        context = SuiteContext(
            suite=ValidationSuite.RELEASE,
            suite_name=suite_name,
            baseline_version=self.baseline_version,
            candidate_version=self.candidate_version,
            request=build_ingest_request(
                seed=seed, count=count, failure_mode=FailureMode.NONE
            ),
        )
        return self._run_release_context(context, failure_mode=failure_mode)

    def _run_release_context(
        self, context: SuiteContext, *, failure_mode: FailureMode
    ) -> ValidationResult:
        started_at = datetime.now(UTC)
        baseline = MarketingEventPipeline(
            service_name=f"sut-{context.baseline_version}"
        )
        candidate = MarketingEventPipeline(
            service_name=f"sut-{context.candidate_version}"
        )

        self.validate_contracts(context.request)
        baseline_response = baseline.ingest(context.request)
        candidate_request = IngestRequest(
            request_id=context.request.request_id,
            idempotency_key=context.request.idempotency_key,
            source_system=context.request.source_system,
            pipeline_version=context.request.pipeline_version,
            submitted_at=context.request.submitted_at,
            events=context.request.events,
            failure_mode=failure_mode,
            schema_version=context.request.schema_version,
        )
        candidate_response = candidate.ingest(candidate_request)

        baseline_rows = baseline.rows_for_request(context.request.request_id)
        candidate_rows = candidate.rows_for_request(context.request.request_id)
        diff = compare_rows("marketing_events", baseline_rows, candidate_rows)

        status = ValidationStatus.PASS
        errors = []
        if not baseline_response.accepted or not candidate_response.accepted:
            status = ValidationStatus.ERROR
            errors.append(
                _error_from_response(
                    "ingest-failed",
                    "baseline or candidate ingest failed",
                    baseline_response
                    if not baseline_response.accepted
                    else candidate_response,
                )
            )
        elif diff.column_diffs:
            status = ValidationStatus.FAIL

        finished_at = datetime.now(UTC)
        total_checks = 3
        passed_checks = (
            3
            if status is ValidationStatus.PASS
            else 2
            if status is ValidationStatus.FAIL
            else 1
        )
        failed_checks = (
            0
            if status is ValidationStatus.PASS
            else 1
            if status is ValidationStatus.FAIL
            else 2
        )
        summary = ValidationSummary(
            total_checks=total_checks,
            passed_checks=passed_checks,
            failed_checks=failed_checks,
        )

        return ValidationResult(
            run_id=uuid4(),
            suite_name=context.suite_name,
            suite=context.suite,
            status=status,
            baseline_version=context.baseline_version,
            candidate_version=context.candidate_version,
            started_at=started_at,
            finished_at=finished_at,
            summary=summary,
            diffs=(diff,),
            telemetry=tuple(baseline_response.telemetry + candidate_response.telemetry),
            errors=tuple(errors),
        )


def _error_from_response(code: str, message: str, response: object):
    from contracts import ErrorEnvelope

    return ErrorEnvelope(
        code=code,
        message=message,
        occurred_at=datetime.now(UTC),
        details={"response": getattr(response, "to_dict", dict)()},
    )
