from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Any
from uuid import UUID, uuid4


class StoreUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class StoredRow:
    table_name: str
    request_id: UUID
    row_id: UUID
    payload: dict[str, Any]


class InMemoryEventStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._available = True
        self._committed: list[StoredRow] = []
        self._pending: list[StoredRow] = []

    @property
    def available(self) -> bool:
        return self._available

    def set_available(self, value: bool) -> None:
        with self._lock:
            self._available = value

    def write(self, table_name: str, request_id: UUID, payload: dict[str, Any], *, pending: bool = False) -> StoredRow:
        with self._lock:
            if not self._available:
                raise StoreUnavailableError("store is unavailable")
            row = StoredRow(table_name=table_name, request_id=request_id, row_id=uuid4(), payload=dict(payload))
            (self._pending if pending else self._committed).append(row)
            return row

    def flush(self) -> int:
        with self._lock:
            flushed = len(self._pending)
            self._committed.extend(self._pending)
            self._pending.clear()
            return flushed

    def rows(self, table_name: str | None = None) -> list[StoredRow]:
        with self._lock:
            rows = self._committed + self._pending
            if table_name is None:
                return list(rows)
            return [row for row in rows if row.table_name == table_name]

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "committed_rows": len(self._committed),
                "pending_rows": len(self._pending),
                "available": int(self._available),
            }
