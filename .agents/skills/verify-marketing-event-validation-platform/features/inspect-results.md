# Inspect results

The result panels let a user inspect system health, the latest suite or ingest outcome, data diffs, logs, and metrics after running the GUI workflows.

## Sub-features

- `inspect-diagnostics`: check SUT health and event counters.
- `inspect-logs-metrics`: correlate the user action with visible log entries and action counters.
- `inspect-diff`: inspect a release result's row/column differences.
- `inspect-failure`: confirm controlled schema drift is reported as a validation failure.

## How to get to it (user POV)

- Open the GUI and inspect the `Diagnostics`, `Latest Result`, `Latest Ingest`, `Latest Diff`, `Logs`, and `Metrics` panels.
- Choose a failure mode in the Run form and submit a release validation to see an intentional mismatch.

## Driving it with Playwright

Preconditions:

- Follow the skill's launch and doctor steps; the GUI reports healthy diagnostics.
- Start from a fresh GUI process so action counters and logs are unambiguous.

- **Cause a visible controlled failure.** In `form[action="/run"]`, select `release`, enter seed `23` and count `3`, select `schema_drift`, then choose `Run`. Observe `Suite result: fail` in the action banner and the `Latest Result` and `Latest Diff` panels.
- **Corroborate the failure.** Read `GET /api/state`; require `latest_result.status == "fail"`, `latest_result.diffs` non-empty, and a nonzero mismatch count in the first diff's column diffs. Require `metrics.runs == 1` and a matching release-validation entry in `logs`.
- **Proof.** Save the before/after accessibility snapshots, screenshot with the banner and panels visible, the read-only state response, and an action transcript under `artifacts/verification/<run-id>/`.

## Gotchas

- The intentional schema-drift journey expects a `fail` result, not `pass`; do not change the failure mode to make the check green.
- A result banner alone is insufficient. Verify the mismatch in `latest_result.diffs` and the matching run count/log.
- The GUI displays the latest state only; a later run can replace the result and change metrics. Capture evidence immediately after the target action.
- The default UI run is in-memory and does not write to MySQL; do not infer database persistence from visible diagnostics or diffs.