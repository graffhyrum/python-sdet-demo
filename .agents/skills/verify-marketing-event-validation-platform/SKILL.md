---
name: verify-marketing-event-validation-platform
description: Verify the Marketing Event Validation Platform through its browser GUI; use when checking lifecycle controls, deterministic fixture seeding, validation suites, or visible diagnostics and results.
---

# Verify the Marketing Event Validation Platform

Use this skill to prove the GUI's user-facing workflows against the local in-memory SUT. Read `features/README.md` first, then the feature recipe being changed. The GUI is the primary surface; the repo also has a CLI report (`uv run python main.py`) and a standalone SUT API (`uv run python -m sut.server`), which are not covered by this GUI feature map.

## Launch

From the repository root, install the pinned toolchain and dependencies once:

```bash
uv sync --frozen
```

The repo pins uv `0.13.12` and Python `3.15.2`. The GUI needs no MySQL or Docker for this verification: `gui.server` creates an in-memory demo state and starts its SUT on an ephemeral loopback port.

Only one GUI instance can use port `8000`. Before launching, check that it is free:

```bash
ss -ltn 'sport = :8000'
```

If the output lists a listener, do not connect to, stop, or reuse it unless you can confirm it is the process started by this verification run. Do not start a second GUI against the same port.

In a dedicated terminal session, run and leave this command in the foreground:

```bash
uv run --frozen python -m gui.server
```

The server prints `GUI running on http://127.0.0.1:8000`. Startup also starts the in-memory SUT, so a usable instance has `started: true`, a non-null `sut_base_url`, and healthy diagnostics from `/api/state`. Wait for these conditions; the log line by itself is not the readiness check. Keep this terminal session open so teardown targets only the process this run started.

## Doctor

Run the following read-only check after launch and before driving. It checks the pinned runtime, rendered app identity, live state, and SUT diagnostics:

```bash
uv --version && uv run --frozen python -c 'import json, subprocess, sys, urllib.request; assert subprocess.check_output(["uv", "--version"], text=True).split()[1] == "0.13.12"; assert sys.version_info[:3] == (3, 15, 2); base="http://127.0.0.1:8000"; page=urllib.request.urlopen(base+"/", timeout=3).read().decode(); state=json.load(urllib.request.urlopen(base+"/api/state", timeout=3)); assert "Marketing Event Validation Platform" in page; assert state["started"] is True; assert state["sut_base_url"]; assert state["diagnostics"]["healthy"] is True; print(json.dumps(state, indent=2, sort_keys=True))'
```

Require uv `0.13.12`, Python `3.15.2`, and a passing command exit status. Also confirm the foreground terminal is the one launched in this run; if the port, process, app identity, or health check is unexpected, stop and investigate rather than driving a shared instance. The doctor does not mutate app state.

## Drive

Use a Playwright-capable browser control against `http://127.0.0.1:8000/`. Drive the actual rendered forms, not `DemoState`, private Python APIs, or test-only routes. Stable handles are the visible button names `Start`, `Stop`, `Seed`, and `Run`, plus the form actions and named controls in `gui/server.py`:

- Seed form: `form[action="/seed"]`, `input[name="seed"]`, `input[name="count"]`, `select[name="failure_mode"]`.
- Run form: `form[action="/run"]`, `select[name="suite"]`, `input[name="seed"]`, `input[name="count"]`, `select[name="failure_mode"]`.
- Result regions: headings `Diagnostics`, `Latest Result`, `Latest Ingest`, `Latest Diff`, `Logs`, and `Metrics`.

The inputs' visible text is not associated with HTML `<label>` elements, so scope selectors to the relevant form instead of guessing textbox accessible names. Run every interaction through the visible UI; after mutations, use the read-only `GET /api/state` view to verify the resulting state and counters. Follow the relevant recipe in `features/` for exact values and observable outcomes.

## Evidence

Store evidence in `artifacts/verification/<run-id>/` in the repository. Capture the user's action and its result, not only a final screen:

- Save an accessibility snapshot before and after the key action, and a screenshot with the app title and resulting state visible.
- Save the read-only `/api/state` response after the action, plus a short `actions.md` recording the feature ID, UI control and values used, observed banner/result, and whether assertions passed.
- Verify side effects through the visible result and state: `metrics`, `logs`, `seed_request`, `latest_result`, `latest_ingest`, and/or `latest_diff`. State is in memory; do not claim a database or file write for GUI-only actions.
- This local demo uses its real in-memory SUT and no external service for the mapped GUI workflows; do not replace the UI path with internal setters or mock the SUT.

Do not delete or overwrite evidence during teardown. If an entry point or expected precondition is unavailable, record the attempted action and exact failure in `actions.md`; do not mark it verified via another entry point.

## Cleanup

Use the GUI's visible `Stop` button to stop the in-memory SUT, then interrupt the dedicated foreground terminal session started by this run (Ctrl-C). Confirm the terminal exits and the browser/session you opened is closed. Never kill a process by name or stop a port owner you did not start. Do not remove `artifacts/verification/<run-id>/`; it is the retained proof. The app has no persistent database state in this local mode.

## Helpers

No project-specific helper scripts are shipped. Use the available Playwright browser controls and the read-only doctor command above; all actions and selectors are specified in this skill and the feature recipes.

## Maintenance

Keep `features/README.md` and the feature recipes aligned with the actual GUI forms and observable state. Use `/maintain-verification-skill` when the UI or its workflows change.