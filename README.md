# Marketing Event Validation Platform

[![ci](https://github.com/graffhyrum/python-sdet-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/graffhyrum/python-sdet-demo/actions/workflows/ci.yml)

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

## Toolchain
Use [uv](https://docs.astral.sh/uv/) `0.13.12` and Python `3.15.2`. Both are pinned: `.python-version` is `3.15.2`, and `[tool.uv] required-version` is `==0.13.12`.

```bash
uv sync --frozen
```

## Quality gate

`uv run python scripts/validate.py` runs the steps below in order. It prints a JSON report. A step failure makes the command exit non-zero. Nothing is skipped.

| Step | Command |
| --- | --- |
| format | `uv run ruff format --check .` |
| audit | `uv audit --frozen --preview-features audit-command` |
| type-check | `uv run mypy` |
| lint | `uv run ruff check .` |
| unit-tests | `uv run python -m unittest discover -s tests -v` |

`uv audit` asks the OSV advisory service about the locked dependencies, including the `mysql` extra and the dev group. uv 0.13.12 still marks that command experimental, so the gate passes `--preview-features audit-command`. It needs network access. A new advisory fails the gate until the dependency is updated and `uv.lock` is committed. The gate does not ignore advisories.

`uv run python scripts/validate.py --full` runs the same gate and then `uv run python main.py`. `--fast` runs the same gate as the default.

GitHub Actions runs `uv sync --frozen` and `uv run python scripts/validate.py` on pushes to `main` and from `workflow_dispatch`.

## Run
- CLI report: `uv run python main.py`
- Quality gate: `uv run python scripts/validate.py`
- Gate plus CLI smoke: `uv run python scripts/validate.py --full`
- GUI: `uv run python -m gui.server`
- SUT API: `uv run python -m sut.server`
- Tests: `uv run python -m unittest discover -s tests -v`
- MySQL integration: `RUN_MYSQL_INTEGRATION=1 uv run --extra mysql python -m unittest tests.integration.test_mysql_integration -v`
- Docker stack: `docker compose up --build`

## Demo flow
1. start the GUI
2. seed deterministic fixtures
3. run contract, ingest, or release suites
4. inspect logs, metrics, traces, diffs, and SUT health/diagnostics

## Validation guard
A project-local pi extension is loaded from `.pi/extensions/project-validation-guard.ts`.
It blocks dangerous shell commands, protects sensitive paths, and re-runs `uv run python scripts/validate.py` after file mutations.

## Notes
- The application code is Python.
- The persistence layer is intentionally demo-sized, with a DB-API seam that can back SQLite or MySQL.
- Docker Compose pins `python:3.15.2-slim`, `mysql:8.4.13`, and `mysql-connector-python==26.10.0`.
- `mypy` is part of the quality gate and is not optional.
