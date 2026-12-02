from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import uuid4

from contracts import ColumnDiff, DataDiff, DiffSeverity, MismatchSample


def compare_rows(
    entity_name: str,
    baseline_rows: Sequence[Any],
    candidate_rows: Sequence[Any],
    *,
    key_fields: Sequence[str] = ("event_id",),
    max_samples: int = 3,
) -> DataDiff:
    baseline_index = _index_rows(baseline_rows, key_fields)
    candidate_index = _index_rows(candidate_rows, key_fields)

    baseline_keys = set(baseline_index)
    candidate_keys = set(candidate_index)
    shared_keys = sorted(baseline_keys & candidate_keys, key=_key_sort)

    column_names = sorted(
        {name for row in baseline_index.values() for name in row}
        | {name for row in candidate_index.values() for name in row}
    )
    column_diffs: list[ColumnDiff] = []
    samples: list[MismatchSample] = []

    for column_name in column_names:
        mismatch_count = 0
        baseline_value = None
        candidate_value = None
        for key in shared_keys:
            left = baseline_index[key]
            right = candidate_index[key]
            if left.get(column_name) != right.get(column_name):
                mismatch_count += 1
                baseline_value = left.get(column_name)
                candidate_value = right.get(column_name)
                if len(samples) < max_samples:
                    samples.append(
                        MismatchSample(
                            key_values={
                                field: key[idx] for idx, field in enumerate(key_fields)
                            },
                            baseline_row=left,
                            candidate_row=right,
                        )
                    )
        if mismatch_count:
            column_diffs.append(
                ColumnDiff(
                    column_name=column_name,
                    baseline_value=baseline_value,
                    candidate_value=candidate_value,
                    mismatch_count=mismatch_count,
                )
            )

    missing_in_candidate = sorted(baseline_keys - candidate_keys, key=_key_sort)
    missing_in_baseline = sorted(candidate_keys - baseline_keys, key=_key_sort)
    if missing_in_candidate:
        column_diffs.append(
            ColumnDiff(
                column_name="missing_in_candidate",
                baseline_value=len(missing_in_candidate),
                candidate_value=0,
                mismatch_count=len(missing_in_candidate),
                severity=DiffSeverity.ERROR,
            )
        )
    if missing_in_baseline:
        column_diffs.append(
            ColumnDiff(
                column_name="missing_in_baseline",
                baseline_value=0,
                candidate_value=len(missing_in_baseline),
                mismatch_count=len(missing_in_baseline),
                severity=DiffSeverity.ERROR,
            )
        )

    return DataDiff(
        entity_name=entity_name,
        baseline_row_count=len(baseline_rows),
        candidate_row_count=len(candidate_rows),
        column_diffs=tuple(column_diffs),
        samples=tuple(samples),
        drilldown_query=_build_drilldown_query(
            entity_name, key_fields, baseline_index, candidate_index
        ),
        severity=_severity_for(column_diffs, baseline_rows, candidate_rows),
        baseline_snapshot_id=uuid4(),
        candidate_snapshot_id=uuid4(),
    )


def _index_rows(
    rows: Sequence[Any], key_fields: Sequence[str]
) -> dict[tuple[Any, ...], dict[str, Any]]:
    indexed: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        payload = _row_payload(row)
        key = tuple(payload.get(field) for field in key_fields)
        indexed[key] = payload
    return indexed


def _row_payload(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return dict(row)
    payload = getattr(row, "payload", None)
    if isinstance(payload, dict):
        return dict(payload)
    raise TypeError("rows must be mappings or objects with a payload mapping")


def _key_sort(key: tuple[Any, ...]) -> str:
    return "|".join(str(item) for item in key)


def _build_drilldown_query(
    entity_name: str,
    key_fields: Sequence[str],
    baseline_index: dict[tuple[Any, ...], dict[str, Any]],
    candidate_index: dict[tuple[Any, ...], dict[str, Any]],
) -> str | None:
    sample_row = next(iter(baseline_index.values()), None)
    if sample_row is None:
        sample_row = next(iter(candidate_index.values()), None)
    if sample_row is None:
        return None
    predicates = [
        f"{field} = '{sample_row.get(field)}'"
        for field in key_fields
        if field in sample_row
    ]
    where_clause = " and ".join(predicates) if predicates else "1 = 1"
    return f"select * from {entity_name} where {where_clause}"


def _severity_for(
    column_diffs: Iterable[ColumnDiff],
    baseline_rows: Sequence[Any],
    candidate_rows: Sequence[Any],
) -> DiffSeverity:
    if len(baseline_rows) != len(candidate_rows):
        return DiffSeverity.ERROR
    if any(diff.severity is DiffSeverity.ERROR for diff in column_diffs):
        return DiffSeverity.ERROR
    if list(column_diffs):
        return DiffSeverity.WARNING
    return DiffSeverity.INFO
