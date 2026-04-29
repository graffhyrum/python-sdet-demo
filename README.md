# Marketing Event Validation Platform

Python SDET portfolio project for contract-first testing, SQL-backed validation, release checks, observability, and demo-friendly operator workflows.

## What it shows
- contract-first design via shared schemas
- behavior-first tests instead of implementation-detail tests
- a fake marketing-event SUT with controlled failure modes
- a live HTTP SUT API plus SQL-style persistence and comparison seams
- GUI-driven demo control with in-place result refresh
- local validation guard via pi extension

## Architecture
- `contracts/` - canonical request, response, diff, telemetry, and error models
- `sut/` - fake marketing pipeline, fixture builders, storage adapters, and HTTP API
- `harness/` - comparison logic and release validation runner
- `gui/` - browser-based control plane and live status view
- `tests/` - contract, SUT, GUI, SQL-store, HTTP API, and harness coverage

## Validation flow
1. lint/type check with `scripts/validate.py`
2. syntax check via `compileall`
3. unit/integration tests via `unittest`
4. smoke validation through `main.py`

## Run
- CLI report: `python main.py`
- Validation report: `python scripts/validate.py --fast`
- Full validation: `python scripts/validate.py --full`
- GUI: `python -m gui.server`
- SUT API: `python -m sut.server`
- Tests: `python -m unittest discover -s tests -v`
- MySQL integration: `RUN_MYSQL_INTEGRATION=1 python -m unittest tests.integration.test_mysql_integration -v`
- Docker stack: `docker compose up --build`

## Dev setup
- `python -m pip install -r requirements-dev.txt`

## Demo flow
1. start the GUI
2. seed deterministic fixtures
3. run contract, ingest, or release suites
4. inspect logs, metrics, traces, diffs, and SUT health/diagnostics

## Validation guard
A project-local pi extension is loaded from `.pi/extensions/project-validation-guard.ts`.
It blocks dangerous shell commands, protects sensitive paths, and re-runs project validation after file mutations.

## Notes
- The repo is Python-only.
- The persistence layer is intentionally demo-sized, with a DB-API seam that can back SQLite or MySQL.
- Docker Compose and CI are included for portfolio realism.
- `mypy` is enforced by the local validation script.
