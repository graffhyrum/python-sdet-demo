from __future__ import annotations

import unittest

from contracts import FailureMode, ValidationStatus
from harness import ValidationHarness, compare_rows
from sut import build_ingest_request


class HarnessTests(unittest.TestCase):
    def test_compare_rows_detects_column_and_row_diffs(self) -> None:
        baseline = [
            {"event_id": "1", "campaign_id": "a", "channel": "web"},
            {"event_id": "2", "campaign_id": "b", "channel": "email"},
        ]
        candidate = [
            {"event_id": "1", "campaign_id": "a", "channel": "web"},
            {"event_id": "2", "campaign_id": "c", "channel": "email"},
            {"event_id": "3", "campaign_id": "d", "channel": "sms"},
        ]

        diff = compare_rows("marketing_events", baseline, candidate)

        self.assertEqual(diff.baseline_row_count, 2)
        self.assertEqual(diff.candidate_row_count, 3)
        self.assertGreaterEqual(diff.row_delta, 1)
        self.assertTrue(
            any(item.column_name == "campaign_id" for item in diff.column_diffs)
        )
        self.assertTrue(
            any(item.column_name == "missing_in_baseline" for item in diff.column_diffs)
        )

    def test_release_validation_passes_for_same_data(self) -> None:
        harness = ValidationHarness()
        result = harness.run_release_validation(seed=12, count=2)

        self.assertEqual(result.status, ValidationStatus.PASS)
        self.assertEqual(result.summary.failed_checks, 0)
        self.assertEqual(len(result.diffs), 1)
        self.assertEqual(result.diffs[0].row_delta, 0)

    def test_release_validation_fails_for_drift_mode(self) -> None:
        harness = ValidationHarness()
        result = harness.run_release_validation(
            seed=13, count=2, failure_mode=FailureMode.SCHEMA_DRIFT
        )

        self.assertEqual(result.status, ValidationStatus.FAIL)
        self.assertGreater(result.diffs[0].column_diffs[0].mismatch_count, 0)

    def test_contract_validation_round_trip(self) -> None:
        harness = ValidationHarness()
        harness.validate_contracts(build_ingest_request(seed=14, count=1))


if __name__ == "__main__":
    unittest.main()
