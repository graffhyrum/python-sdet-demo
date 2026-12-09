# Marketing Event Validation Platform

[![CI](https://github.com/graffhyrum/python-sdet-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/graffhyrum/python-sdet-demo/actions/workflows/ci.yml)

A small Python SDET portfolio demo for checking marketing-event contracts, comparing baseline and candidate behavior, and inspecting validation results through a local web UI.

```bash
uv sync --frozen
uv run python main.py
```

## The problem

Data-pipeline changes can preserve an HTTP status code while changing event shapes or persisted rows. A one-off assertion often makes that drift difficult to reproduce, compare, and explain.

## The approach

This repository puts request and response models in a shared `contracts` module, runs a fake event pipeline through a validation harness, and reports behavioral differences. The GUI makes the demo operable without manually coordinating every step.

| Capability | Example in this repository |
| --- | --- |
| Shared contracts | `contracts/models.py` validates and serializes ingest requests and results. |
| Release comparison | `uv run python main.py` compares baseline and candidate pipeline output and prints a JSON report. |
| Injected scenarios | The GUI can run `schema_drift`, `duplicate_events`, and `delayed_writes` modes. |
| Operator view | The GUI shows diagnostics, latest results and diffs, logs, and counters. |
| SQL seam | `DbApiEventStore` works with SQLite in unit tests; the optional MySQL adapter has an integration test. |

## Quick example

In one terminal, install the locked development dependencies and start the GUI:

```bash
uv sync --frozen
uv run python -m gui.server
```

In another terminal, inspect its state and run the CLI release check:

```bash
curl --fail http://127.0.0.1:8000/api/state
uv run python main.py
```

Open <http://127.0.0.1:8000>, choose **Start**, seed a batch, and run a contract, ingest, or release suite. Use `schema_drift` in a release run to get `FAIL`. `duplicate_events` adds an error-severity row-count diff while leaving overall status `PASS`; inspect `delayed_writes` with the `ingest` suite to see pending writes in diagnostics (release comparison includes pending rows and remains `PASS`).

## Design principles

- **Contracts before consumers:** canonical external data shapes live in `contracts/` and are shared by the SUT, harness, and GUI.
- **Test behavior at the seams:** tests exercise serialized contracts, HTTP behavior, and stored-row comparisons rather than private helper ordering.
- **Compare, then explain:** release validation compares baseline and candidate rows and returns a structured result with diffs and telemetry references.
- **Keep the demo small and honest:** the marketing pipeline is fake; the project demonstrates testing patterns, not production throughput or business rules.

## How it compares

| Approach | Strength | Trade-off compared with this demo |
| --- | --- | --- |
| One-off validation script | Fast to write for a narrow check. | This project adds shared contracts, a reusable harness, structured diffs, and an operator view. |
| Production marketing platform | Real integrations, operational controls, and business behavior. | This demo intentionally omits those concerns so its SDET workflows stay inspectable and self-contained. |
| This repository | A compact example of contract-first, behavior-focused release validation. | It is not a production service and its default runtime data is in memory. |

## Choose how to run it

There is no published package or `curl | bash` installer; run from the source checkout.

### Recommended: `uv`

Use Python `3.15.2` (pinned in `.python-version`) and [uv](https://docs.astral.sh/uv/) `0.13.13` (pinned by CI and in `docs/pyproject.toml`), then install from the lock file:

```bash
uv sync --frozen
```

In this checkout, `uv.lock` is at the repository root but `pyproject.toml` is under `docs/`. Root-level `uv` commands therefore use lock-only mode, which `uv` currently reports as experimental; `uv sync --frozen --dry-run` was verified to resolve the lock with that warning.

### Python directly

The core CLI, GUI, SUT, and default unit tests use the Python standard library. With Python `3.15.2` available, you can run `python main.py` or `python -m unittest discover -s tests -v` from the repository root without installing the optional MySQL connector. Use `uv` for the pinned lint, formatting, type-checking, and audit tools.

### Docker Compose

With Docker Compose available, start the GUI, standalone SUT API, MySQL service, and MySQL integration-test service:

```bash
docker compose up --build
```

The GUI is at <http://localhost:8000> and the standalone SUT API is at <http://localhost:8080>. Compose also starts a MySQL integration-test service, which exits after its test run. It depends on MySQL starting, but not on the MySQL health check completing, so the test can race database initialization; if it fails to connect, wait for MySQL to become healthy and rerun that service. The GUI's **Start** action launches its own managed in-process SUT; it does not send its runs to the separate `sut` container.

## Quick start

1. Install Python `3.15.2` and uv `0.13.13`.
2. From the repository root, install the locked tools with `uv sync --frozen`.
3. Print a sample release-validation report with `uv run python main.py`.
4. Run the full local quality gate with `uv run python scripts/validate.py`.
5. For the browser demo, run `uv run python -m gui.server` and visit <http://127.0.0.1:8000>.

## Commands

| Command | What it does |
| --- | --- |
| `uv sync --frozen` | Installs the pinned development tools and verifies the lock file without updating it. |
| `uv run python main.py` | Runs a release comparison using seed `1` and two events; prints the result as JSON. |
| `uv run python scripts/validate.py` | Runs the format check, dependency audit, mypy, lint, and unit tests in order. Prints a JSON report and exits non-zero if a step fails. |
| `uv run python scripts/validate.py --fast` | Runs the same quality gate as the default command. |
| `uv run python scripts/validate.py --full` | Runs the quality gate, then the `main.py` CLI smoke check. |
| `uv run python -m gui.server` | Starts the browser control plane on `127.0.0.1:8000`. |
| `uv run python -m sut.server` | Starts the standalone SUT HTTP API on `127.0.0.1:8080`. |
| `uv run python -m unittest discover -s tests -v` | Runs the default unit and local integration-style tests; the MySQL test is skipped unless explicitly enabled. |
| `RUN_MYSQL_INTEGRATION=1 uv run --extra mysql python -m unittest tests.integration.test_mysql_integration -v` | Runs the optional MySQL adapter integration test against a reachable MySQL database. |
| `docker compose up --build` | Builds and starts the Compose demo, including MySQL and the MySQL test service. |

### GUI workflow

The GUI provides **Start**, **Stop**, **Seed**, and **Run** actions. It supports the `contract`, `ingest`, and `release` suites; fixture seed and count fields; and the `none`, `schema_drift`, `duplicate_events`, and `delayed_writes` failure modes. The page displays the latest result, ingest response, diff, diagnostics, log entries, and counters.

### SUT HTTP API

Start the standalone API with `uv run python -m sut.server`. It listens on `127.0.0.1:8080` and uses an in-memory store by default.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Returns health and storage-availability status. |
| `GET /diagnostics` | Returns pipeline counters, active failure mode, latest request, and telemetry references. |
| `POST /ingest` | Validates and ingests a JSON `IngestRequest`. |
| `POST /flush` | Flushes pending writes and returns updated diagnostics. |

For example, send an empty batch to check the ingest route (the request still needs an idempotency key and source system):

```bash
curl --fail http://127.0.0.1:8080/health
curl --fail -X POST http://127.0.0.1:8080/ingest \
  -H 'Content-Type: application/json' \
  --data '{"idempotency_key":"docs-demo","source_system":"docs","events":[]}'
```

## Architecture

```mermaid
flowchart TB
    browser["Browser operator"] -->|HTTP| gui["GUI server :8000"]
    gui --> state["DemoState"]
    state --> client["SUT API client"]
    client -->|HTTP| managed_sut["Managed SUT API on an ephemeral local port"]
    managed_sut --> managed_pipeline["MarketingEventPipeline"]
    managed_pipeline --> managed_store["InMemoryEventStore"]

    main["main.py"] --> harness["ValidationHarness"]
    harness --> baseline["Baseline pipeline"]
    harness --> candidate["Candidate pipeline"]
    baseline --> baseline_store["Baseline in-memory store"]
    candidate --> candidate_store["Candidate in-memory store"]
    baseline_store --> row_diff["compare_rows"]
    candidate_store --> row_diff
    row_diff --> diff["DataDiff"]
    diff -->|included by harness| result["ValidationResult"]
    result -->|serialized by main.py| json_report["JSON report"]

    standalone["Standalone SUT API :8080"] --> standalone_pipeline["MarketingEventPipeline"]
    standalone_pipeline --> standalone_store["InMemoryEventStore"]

    mysql_test["MySQL integration test"] --> mysql_store["MySQL adapter / DbApiEventStore"]
    mysql_store --> mysql["MySQL :3306"]
    sqlite_test["SQLite store tests"] --> sqlite_store["DbApiEventStore"]
    sqlite_store --> sqlite["SQLite in-memory database"]

    state -. uses shared models .-> contracts["contracts/models.py"]
    managed_pipeline -. uses shared models .-> contracts
    harness -. uses shared models .-> contracts
    standalone_pipeline -. uses shared models .-> contracts
```

| Path | Responsibility |
| --- | --- |
| `contracts/` | Canonical request, response, diff, telemetry, and error models. |
| `sut/` | Fake marketing-event pipeline, seeded fixture builders, storage abstractions, optional MySQL adapter, and HTTP API. |
| `harness/` | Contract round-trip checks, baseline/candidate in-memory runs, and row comparison. |
| `gui/` | Local browser control plane and latest-run status view. |
| `tests/` | Contract, SUT, GUI, API, harness, SQL-store, and optional MySQL coverage. |
| `docs/` | Product context, architecture decisions, upgrade notes, and uv/lint/type-check configuration. |

The GUI-managed SUT, standalone SUT, and CLI release harness use `InMemoryEventStore` by default. `DbApiEventStore` is tested with SQLite and can use the optional MySQL connector, but the normal GUI and standalone SUT startup paths do not automatically connect to MySQL. The Compose MySQL service is used by the separate MySQL integration-test path.

## Configuration

The optional MySQL adapter reads these environment variables. The default credentials and database match Compose; Compose overrides `MYSQL_HOST` to `mysql` so the test container can reach the database. These defaults are for a disposable demo database, not production secrets.

| Variable | Default | Description |
| --- | --- | --- |
| `MYSQL_HOST` | `127.0.0.1` | MySQL hostname (`mysql` inside the Compose network). |
| `MYSQL_PORT` | `3306` | MySQL port. |
| `MYSQL_USER` | `demo` | Database user. |
| `MYSQL_PASSWORD` | `demo` | Database password. |
| `MYSQL_DATABASE` | `marketing_events` | Database name. |
| `RUN_MYSQL_INTEGRATION` | unset | Set to `1` to enable the optional integration test. |

The test command also enables the `mysql` optional dependency with `uv run --extra mysql`. The ordinary GUI and SUT do not read these settings to change their default in-memory store.

## Quality gate and CI

`uv run python scripts/validate.py` runs every step below in order and emits a JSON report. No step is skipped after an earlier failure.

| Step | Check |
| --- | --- |
| Format | `ruff format --check .` |
| Dependency audit | `uv audit --frozen --preview-features audit-command` |
| Type check | `mypy` over the configured source and test paths. |
| Lint | `ruff check .` |
| Unit tests | `python -m unittest discover -s tests -v` |

The audit queries the OSV advisory service for the locked dependencies, including the optional MySQL and development dependencies, so the quality gate needs network access. It does not ignore reported advisories. GitHub Actions runs `uv sync --frozen` and the default quality gate on pushes to `main` and on manual dispatch.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `uv sync --frozen` rejects the tool version | Check `uv --version`; the project requires `0.13.13`. Check `python --version`; the project pins `3.15.2`. |
| The audit cannot reach OSV or the gate fails at `audit` | Allow network access to the OSV advisory service, then rerun `uv run python scripts/validate.py`. |
| GUI or SUT reports that the address is already in use | Stop the other process using port `8000` or `8080`. Compose also publishes MySQL on port `3306`. |
| MySQL integration cannot connect | Start a local MySQL database or `docker compose up -d mysql`; set `MYSQL_*` for your connection and confirm the server is ready before rerunning the integration command. |
| MySQL connector is missing | Run the integration command with `uv run --extra mysql` as shown above. |
| Compose cannot start its containers | Check that Docker is running and that the published ports are available, then retry `docker compose up --build`. |

## Limitations

- The marketing pipeline and fixtures are synthetic; this project is not a production event-processing service.
- The GUI and standalone SUT use in-memory storage by default, so data is not durable across restarts.
- Seeded fixture values are repeatable, but each generated batch receives a fresh UUID; identical seeds do not make every serialized field byte-for-byte identical.
- The release harness currently marks column-level differences as `FAIL`; a row-count-only difference such as `duplicate_events` can produce an `ERROR`-severity diff while the overall result remains `PASS`.
- The MySQL adapter is an optional storage seam tested separately; the regular GUI and standalone SUT do not use it automatically.
- The local HTTP servers are demo controls, not hardened public services: they provide no authentication or TLS.
- The project does not include cloud deployment, production-scale guarantees, or a full observability backend.

## FAQ

### Is this a real marketing platform?

No. It is a small fake system built to demonstrate contract-first testing, data comparison, release checks, and operator-facing diagnostics.

### Do I need MySQL to run the demo?

No. The CLI, GUI, and standalone SUT use `InMemoryEventStore`; the default tests also exercise the DB-API store with SQLite. MySQL is needed only for the optional MySQL integration test and its Compose service.

### How do I see a validation failure?

Start the GUI, choose the `release` suite, and select `schema_drift` to get an overall `FAIL` result. `duplicate_events` produces a row-count diff with error severity but currently leaves the overall result `PASS`. To inspect `delayed_writes`, select it in the Seed form and run the `ingest` suite; it leaves the managed SUT's writes pending and visible in diagnostics. In a release run, candidate pending rows are included in comparison, so the overall result remains `PASS`.

### Are fixtures fully deterministic?

The seed controls generated event values, but a new batch UUID is generated for each fixture batch. Reports from separate runs can therefore differ in UUID fields.

### Why can the quality gate fail when tests pass?

The gate also runs formatting, type checks, lint, and a dependency audit. In particular, the audit needs network access to OSV and can fail independently of the test suite.

### Does CI publish test artifacts?

No. The current workflow checks out the source, installs the locked dependencies, and runs the quality gate; it does not publish run artifacts.

## License

There is currently no `LICENSE` file in this repository. Check with the repository owner before redistributing it.
