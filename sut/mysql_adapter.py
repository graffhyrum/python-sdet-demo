from __future__ import annotations

from dataclasses import dataclass
from os import environ
from typing import Any

from .store import DbApiEventStore


@dataclass(frozen=True, slots=True)
class MySQLSettings:
    host: str = "127.0.0.1"
    port: int = 3306
    user: str = "demo"
    password: str = "demo"
    database: str = "marketing_events"

    @classmethod
    def from_env(cls) -> MySQLSettings:
        defaults = cls()
        return cls(
            host=environ.get("MYSQL_HOST", defaults.host),
            port=int(environ.get("MYSQL_PORT", str(defaults.port))),
            user=environ.get("MYSQL_USER", defaults.user),
            password=environ.get("MYSQL_PASSWORD", defaults.password),
            database=environ.get("MYSQL_DATABASE", defaults.database),
        )


def create_mysql_connection(settings: MySQLSettings | None = None) -> Any:
    settings = settings or MySQLSettings.from_env()
    try:
        import mysql.connector  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "mysql-connector-python is not installed; use the Docker test path or install the package"
        ) from exc

    return mysql.connector.connect(
        host=settings.host,
        port=settings.port,
        user=settings.user,
        password=settings.password,
        database=settings.database,
        autocommit=True,
    )


def create_mysql_store(settings: MySQLSettings | None = None) -> DbApiEventStore:
    return DbApiEventStore(
        create_mysql_connection(settings),
        parameter_marker="%s",
    )
