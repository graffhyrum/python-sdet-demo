from __future__ import annotations

import sqlite3
from collections import Counter
from itertools import product
from typing import Any
from uuid import UUID

from sut import (
    DbApiEventStore,
    EventStore,
    InMemoryEventStore,
    StoreUnavailableError,
)

OPERATIONS = ("write-committed", "write-pending", "flush", "offline", "online")
MAX_TRACE_LENGTH = 5


def _fail_if(
    condition: bool, message: str, backend: str, trace: tuple[str, ...]
) -> None:
    if condition:
        raise AssertionError(f"{backend} {trace!r}: {message}")


def _payload_counts(rows: list[Any]) -> Counter[tuple[tuple[str, Any], ...]]:
    return Counter(tuple(sorted(row.payload.items())) for row in rows)


def _verify_trace(trace: tuple[str, ...], backend: str) -> None:
    connection: sqlite3.Connection | None = None
    if backend == "DbApiEventStore":
        connection = sqlite3.connect(":memory:")
        store: EventStore = DbApiEventStore(connection)
    else:
        store = InMemoryEventStore()

    available = True
    committed: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []

    try:
        for position, operation in enumerate(trace):
            if operation == "offline":
                store.set_available(False)
                available = False
            elif operation == "online":
                store.set_available(True)
                available = True
            elif operation == "flush":
                expected_flushed = len(pending)
                actual_flushed = store.flush()
                _fail_if(
                    actual_flushed != expected_flushed,
                    f"flush returned {actual_flushed}, expected {expected_flushed}",
                    backend,
                    trace,
                )
                committed.extend(pending)
                pending.clear()
            else:
                payload = {"action": operation, "position": position}
                should_be_pending = operation == "write-pending"
                if not available:
                    try:
                        store.write(
                            "marketing_events",
                            UUID(int=1),
                            payload,
                            pending=should_be_pending,
                        )
                    except StoreUnavailableError:
                        pass
                    else:
                        raise AssertionError(
                            f"{backend} {trace!r}: unavailable write succeeded"
                        )
                else:
                    store.write(
                        "marketing_events",
                        UUID(int=1),
                        payload,
                        pending=should_be_pending,
                    )
                    (pending if should_be_pending else committed).append(payload)

            snapshot = store.snapshot()
            rows = store.rows()
            expected_rows = committed + pending
            _fail_if(
                snapshot["committed_rows"] != len(committed),
                "committed_rows does not match the reference state",
                backend,
                trace,
            )
            _fail_if(
                snapshot["pending_rows"] != len(pending),
                "pending_rows does not match the reference state",
                backend,
                trace,
            )
            _fail_if(
                snapshot["committed_rows"] + snapshot["pending_rows"] != len(rows),
                "snapshot row counts do not conserve stored rows",
                backend,
                trace,
            )
            _fail_if(
                snapshot["available"] != int(available) or store.available != available,
                "availability does not match the reference state",
                backend,
                trace,
            )
            actual_payload_counts = _payload_counts(rows)
            expected_payload_counts = Counter(
                tuple(sorted(payload.items())) for payload in expected_rows
            )
            _fail_if(
                actual_payload_counts != expected_payload_counts,
                "stored payloads do not match accepted writes",
                backend,
                trace,
            )
    finally:
        if connection is not None:
            connection.close()


def main() -> None:
    traces_per_backend = sum(
        len(OPERATIONS) ** length for length in range(MAX_TRACE_LENGTH + 1)
    )
    for backend in ("InMemoryEventStore", "DbApiEventStore"):
        for length in range(MAX_TRACE_LENGTH + 1):
            for trace in product(OPERATIONS, repeat=length):
                _verify_trace(trace, backend)
    print(
        f"Verified {traces_per_backend:,} traces per backend "
        f"(0–{MAX_TRACE_LENGTH} operations) against InMemoryEventStore "
        "and SQLite-backed DbApiEventStore."
    )


if __name__ == "__main__":
    main()
