from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from json import dumps, loads
from threading import Lock
from typing import Any, Protocol, runtime_checkable
from uuid import UUID, uuid4


class StoreUnavailableError(RuntimeError):
    pass


class DbApiConnection(Protocol):
    def cursor(self) -> Any: ...

    def commit(self) -> None: ...


@dataclass(frozen=True, slots=True)
class StoredRow:
    table_name: str
    request_id: UUID
    row_id: UUID
    payload: dict[str, Any]


@runtime_checkable
class EventStore(Protocol):
    @property
    def available(self) -> bool: ...

    def set_available(self, value: bool) -> None: ...

    def write(
        self,
        table_name: str,
        request_id: UUID,
        payload: dict[str, Any],
        *,
        pending: bool = False,
    ) -> StoredRow: ...

    def flush(self) -> int: ...

    def rows(self, table_name: str | None = None) -> list[StoredRow]: ...

    def snapshot(self) -> dict[str, int]: ...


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

    def write(
        self,
        table_name: str,
        request_id: UUID,
        payload: dict[str, Any],
        *,
        pending: bool = False,
    ) -> StoredRow:
        with self._lock:
            if not self._available:
                raise StoreUnavailableError("store is unavailable")
            row = StoredRow(
                table_name=table_name,
                request_id=request_id,
                row_id=uuid4(),
                payload=dict(payload),
            )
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


class DbApiEventStore:
    """SQL-backed event store using a DB-API 2.0 connection.

    This is compatible with SQLite for tests and MySQL for real runs.
    """

    def __init__(
        self,
        connection: DbApiConnection,
        *,
        table_name: str = "marketing_events",
        parameter_marker: str = "?",
    ) -> None:
        self._lock = Lock()
        self._connection = connection
        self._table_name = table_name
        self._parameter_marker = parameter_marker
        self._available = True
        self._initialize_schema()

    @property
    def available(self) -> bool:
        return self._available

    def set_available(self, value: bool) -> None:
        with self._lock:
            self._available = value

    def write(
        self,
        table_name: str,
        request_id: UUID,
        payload: dict[str, Any],
        *,
        pending: bool = False,
    ) -> StoredRow:
        with self._lock:
            if not self._available:
                raise StoreUnavailableError("store is unavailable")
            row = StoredRow(
                table_name=table_name,
                request_id=request_id,
                row_id=uuid4(),
                payload=dict(payload),
            )
            with closing(self._connection.cursor()) as cursor:
                cursor.execute(
                    f"""
                    INSERT INTO event_rows (row_id, request_id, table_name, payload, pending)
                    VALUES (
                        {self._parameter_marker},
                        {self._parameter_marker},
                        {self._parameter_marker},
                        {self._parameter_marker},
                        {self._parameter_marker}
                    )
                    """,
                    (
                        str(row.row_id),
                        str(row.request_id),
                        row.table_name,
                        dumps(row.payload, sort_keys=True, separators=(",", ":")),
                        1 if pending else 0,
                    ),
                )
            self._connection.commit()
            return row

    def flush(self) -> int:
        with self._lock:
            with closing(self._connection.cursor()) as cursor:
                cursor.execute("SELECT COUNT(*) FROM event_rows WHERE pending = 1")
                (flushed,) = cursor.fetchone()
                cursor.execute("UPDATE event_rows SET pending = 0 WHERE pending = 1")
            self._connection.commit()
            return int(flushed)

    def rows(self, table_name: str | None = None) -> list[StoredRow]:
        with self._lock:
            query = "SELECT row_id, request_id, table_name, payload FROM event_rows"
            params: tuple[Any, ...] = ()
            if table_name is not None:
                query += f" WHERE table_name = {self._parameter_marker}"
                params = (table_name,)
            query += " ORDER BY row_id"
            with closing(self._connection.cursor()) as cursor:
                cursor.execute(query, params)
                rows = []
                for row_id, request_id, row_table, payload in cursor.fetchall():
                    rows.append(
                        StoredRow(
                            table_name=row_table,
                            request_id=UUID(str(request_id)),
                            row_id=UUID(str(row_id)),
                            payload=loads(payload),
                        )
                    )
            return rows

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            with closing(self._connection.cursor()) as cursor:
                cursor.execute("SELECT COUNT(*) FROM event_rows WHERE pending = 0")
                (committed_rows,) = cursor.fetchone()
                cursor.execute("SELECT COUNT(*) FROM event_rows WHERE pending = 1")
                (pending_rows,) = cursor.fetchone()
            return {
                "committed_rows": int(committed_rows),
                "pending_rows": int(pending_rows),
                "available": int(self._available),
            }

    def _initialize_schema(self) -> None:
        with self._lock:
            with closing(self._connection.cursor()) as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS event_rows (
                        row_id VARCHAR(36) PRIMARY KEY,
                        request_id TEXT NOT NULL,
                        table_name TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        pending INTEGER NOT NULL DEFAULT 0
                    )
                    """
                )
            self._connection.commit()
