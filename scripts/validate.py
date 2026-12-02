from __future__ import annotations

import argparse
import json
import subprocess
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = "uv"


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
    proc = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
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


def validate(full: bool) -> tuple[bool, list[StepResult]]:
    steps = [
        run_command("format", [UV, "run", "ruff", "format", "--check", "."]),
        run_command(
            "audit",
            [UV, "audit", "--frozen", "--preview-features", "audit-command"],
        ),
        run_command(
            "type-check",
            [
                UV,
                "run",
                "mypy",
                "contracts",
                "sut",
                "harness",
                "gui",
                "tests",
                "main.py",
                "scripts/validate.py",
            ],
        ),
        run_command("lint", [UV, "run", "ruff", "check", "."]),
        run_command(
            "unit-tests",
            [UV, "run", "python", "-m", "unittest", "discover", "-s", "tests", "-v"],
        ),
    ]
    if full:
        steps.append(run_command("smoke", [UV, "run", "python", "main.py"]))

    ok = all(step.status == "passed" for step in steps)
    return ok, steps


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fast", action="store_true", help="Run the quality gate (default)"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Run the quality gate and the CLI smoke check",
    )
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
