# Verification proof: `run-release`

- **Instance:** `http://127.0.0.1:8000/`, started with `uv run --frozen python -m gui.server`.
- **Doctor:** `uv 0.13.12`, Python `3.15.2`, expected page title, `started == true`, non-null SUT URL, and healthy diagnostics; all checks passed before driving.
- **Baseline:** `before.json` and `before.aria.txt` show a healthy, started GUI with `metrics.runs == 0`, `metrics.seeds == 0`, and no latest result.
- **User action:** In the rendered `form[action="/run"]`, selected suite `release`, entered seed `23` and count `3`, selected failure mode `none`, and clicked the visible `Run` button.
- **Visible result:** The action banner displayed `Suite result: pass`; the `Latest Diff` panel showed 3 baseline rows, 3 candidate rows, and no column diffs.
- **State assertions:** `after.json` reports `latest_result.suite == "release"`, `latest_result.status == "pass"`, `latest_result.summary.failed_checks == 0`, `metrics.runs == 1`, `baseline_row_count == candidate_row_count == 3`, and `column_diffs == []`.
- **Evidence:** `after.aria.txt`, `after.png`, and `after.json` preserve the resulting view and state; `cleanup-state.json` preserves the post-Stop state. No database/filesystem side effect is claimed for this in-memory workflow.
- **Cleanup:** Clicked the visible `Stop` button, verified `started == false`, `sut_base_url == null`, and `metrics.stops == 1`, then stopped only this run's server process and closed its browser.
- **Outcome:** Passed through the user-facing GUI; all proof artifacts remain in this directory after cleanup.