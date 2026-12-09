# Marketing Event Validation Platform verification map

This map covers the primary user surface, the browser-based GUI. Read the matching feature recipe before driving the app; the recipes verify user workflows through the visible forms and corroborate outcomes through the read-only GUI state view.

## Baseline preconditions

- Run `uv sync --frozen` from the repository root; the project requires uv `0.13.12` and Python `3.15.2`.
- Start the GUI with `uv run --frozen python -m gui.server` in a dedicated foreground terminal.
- Use `http://127.0.0.1:8000/`; do not drive a listener that this run did not start.
- The GUI startup starts its in-memory SUT automatically. Require `started: true`, non-null `sut_base_url`, and healthy diagnostics before driving.
- The GUI port is fixed; only one instance can run at a time. No MySQL or Docker is needed for these recipes.
- Save each proof under `artifacts/verification/<run-id>/` and retain it after cleanup.

## Driving conventions

- Prefer Playwright role selectors for visible buttons and headings. Scope controls without accessible labels to `form[action="/seed"]` or `form[action="/run"]` and their stable `name` attributes.
- Submit forms as a user would. `/api/state` is read-only corroboration, not a substitute for the visible action.
- Begin each recipe with a fresh GUI process unless it explicitly continues from a prior action. Record the observed baseline state before mutations.
- Capture the action and resulting screen/state; verify relevant metrics and logs as well as visible output.
- Stop the in-memory SUT through the visible `Stop` control, interrupt only the foreground GUI process started by this run, and keep evidence.

## Features

- [Lifecycle controls](./lifecycle-controls.md) covers GUI start/stop and a healthy running instance.
- [Seed fixtures](./seed-fixtures.md) covers deterministic fixture generation and visible seed confirmation.
- [Run validation](./run-validation.md) covers release, contract, and ingest suite selection and results.
- [Inspect results](./inspect-results.md) covers visible diagnostics, logs, metrics, and data diffs, including an intentional schema-drift result.