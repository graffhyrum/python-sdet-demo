# Run validation

Run validation lets a user select a suite, provide a fixture seed and count, and inspect its pass/fail result in the GUI.

## Sub-features

- `run-release`: compare baseline and candidate behavior in the release suite.
- `run-contract`: validate the contract suite.
- `run-ingest`: run a direct ingest through the selected SUT.
- `run-failure-mode`: run a suite with a controlled SUT failure mode.

## How to get to it (user POV)

- Open the GUI and use the form with the `Run` button.
- Select `release`, `contract`, or `ingest`, set seed and count, and select a failure mode.

## Driving it with Playwright

Preconditions:

- Follow the skill's launch and doctor steps; the GUI reports `started: true`.
- No suite needs a previously seeded batch: the Run form accepts seed and count and creates a request as needed.

- **Run a release check.** In `form[action="/run"]`, select `release` in `select[name="suite"]`, set `input[name="seed"]` to `23` and `input[name="count"]` to `3`, select `none` in `select[name="failure_mode"]`, then choose `Run`. Observe `Suite result: pass` and the `Latest Result` region.
- **Verify the result.** Read `GET /api/state`; require `latest_result.suite == "release"`, `latest_result.status == "pass"`, `latest_result.summary.failed_checks == 0`, and `metrics.runs == 1`. In the first diff require `baseline_row_count == candidate_row_count == 3` and an empty `column_diffs` array.
- **Proof.** Capture the before/after accessibility snapshots, a screenshot showing the latest result, the resulting `/api/state`, and an action transcript under `artifacts/verification/<run-id>/`.

## Gotchas

- Scope `seed`, `count`, and `failure_mode` to `form[action="/run"]`; the Seed form has controls with the same names.
- The GUI's default release run uses no failure mode. Set the selector explicitly so the run is reproducible.
- The `contract` suite reports a contract pass; the `ingest` suite populates `latest_ingest` rather than `latest_result`. Assert the result field corresponding to the selected suite.
- `schema drift` is expected to make release validation fail. A fail result is the correct outcome for that intentional fault, not a broken verification environment.