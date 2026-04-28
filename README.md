# Marketing Event Validation Platform

Python SDET portfolio project for contract-first testing, SQL-style data validation, release checks, and observability.

## Modules
- `contracts` - shared schemas
- `sut` - fake marketing pipeline
- `harness` - validation and diffs
- `gui` - web control plane

## Run
- CLI report: `python main.py`
- GUI: `python -m gui.server`
- Tests: `python -m unittest discover -s tests -v`

## Demo flow
1. start GUI
2. seed deterministic fixtures
3. run contract / ingest / release suites
4. inspect logs, metrics, diffs, and traces

## Notes
- The repo is Python-only.
- The persistence layer is intentionally demo-sized.
- Docker Compose and CI files are included for portfolio realism.
