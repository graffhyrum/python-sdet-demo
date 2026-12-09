# Dependency Upgrade Log

**Date:** 2026-12-09  |  **Project:** pythonsdetdemo  |  **Language:** Python
**Manifest:** `pyproject.toml` / `uv.lock`

## Summary

- **Package dependencies updated:** 0
- **Already at latest stable:** 3
- **Toolchain updated:** `uv` 0.13.12 → 0.13.13
- **Failed:** 0

## Package Dependencies

| Package | Locked version | Status | Source |
| --- | --- | --- | --- |
| `mysql-connector-python` | 26.10.0 | Latest stable | [PyPI](https://pypi.org/project/mysql-connector-python/) |
| `mypy` | 2.4.1 | Latest stable | [PyPI](https://pypi.org/project/mypy/) |
| `ruff` | 0.17.6 | Latest stable | [PyPI](https://pypi.org/project/ruff/) |

## Toolchain

### `uv`: 0.13.12 → 0.13.13

- **Changelog:** [uv 0.13.13 release notes](https://github.com/astral-sh/uv/releases/tag/0.13.13)
- **Changes:** Patch release with bug fixes and enhancements; no breaking changes listed.
- Updated the exact version pin in `pyproject.toml`, `README.md`, and `.github/workflows/ci.yml`.

## Verification

- `uv lock --check`: passed.
- `uv lock --upgrade --dry-run`: no lockfile changes detected.
- `uv run python scripts/validate.py`: passed (format, audit, type-check, lint, and 25 unit tests; one optional MySQL integration test skipped).
- Audit queried the OSV advisory service and found no known vulnerabilities.