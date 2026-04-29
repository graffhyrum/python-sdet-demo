from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


@dataclass(slots=True)
class StepResult:
    name: str
    status: str
    duration_ms: int
    command: list[str]
    stdout: str = ""
    stderr: str = ""
    skipped_reason: str | None = None


def run_command(name: str, command: Sequence[str]) -> StepResult:
    started = time.perf_counter()
    proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    duration_ms = int((time.perf_counter() - started) * 1000)
    status = "passed" if proc.returncode == 0 else "failed"
    return StepResult(
        name=name,
        status=status,
        duration_ms=duration_ms,
        command=list(command),
        stdout=proc.stdout,
        stderr=proc.stderr,
    )


def maybe_run_type_check() -> StepResult:
    if importlib.util.find_spec("mypy") is None:
        return StepResult(
            name="type-check",
            status="skipped",
            duration_ms=0,
            command=[PYTHON, "-m", "mypy"],
            skipped_reason="mypy is not installed (install requirements-dev.txt)",
        )
    return run_command(
        "type-check",
        [PYTHON, "-m", "mypy", "contracts", "sut", "harness", "gui", "tests", "main.py", "scripts/validate.py"],
    )


def validate(full: bool) -> tuple[bool, list[StepResult]]:
    steps = [
        maybe_run_type_check(),
        run_command("syntax-check", [PYTHON, "-m", "compileall", "-q", "contracts", "sut", "harness", "gui", "tests", "main.py"]),
        run_command("unit-tests", [PYTHON, "-m", "unittest", "discover", "-s", "tests", "-v"]),
    ]
    if full:
        steps.append(run_command("smoke", [PYTHON, "main.py"]))

    ok = all(step.status in {"passed", "skipped"} for step in steps)
    return ok, steps


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true", help="Run fast validation (default)")
    parser.add_argument("--full", action="store_true", help="Run smoke checks in addition to fast validation")
    args = parser.parse_args()

    full = args.full
    ok, steps = validate(full=full)
    payload = {
        "ok": ok,
        "mode": "full" if full else "fast",
        "steps": [asdict(step) for step in steps],
    }
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
