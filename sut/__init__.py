"""Fake marketing event pipeline SUT."""

from .client import SutApiClient
from .fixtures import build_ingest_request, build_marketing_event_batch
from .mysql_adapter import MySQLSettings, create_mysql_connection, create_mysql_store
from .pipeline import MarketingEventPipeline
from .server import SutApiServer, create_server, run_server
from .store import (
    DbApiEventStore,
    EventStore,
    InMemoryEventStore,
    StoredRow,
    StoreUnavailableError,
)

__all__ = [
    "DbApiEventStore",
    "EventStore",
    "InMemoryEventStore",
    "MarketingEventPipeline",
    "MySQLSettings",
    "StoreUnavailableError",
    "StoredRow",
    "SutApiClient",
    "SutApiServer",
    "build_ingest_request",
    "build_marketing_event_batch",
    "create_mysql_connection",
    "create_mysql_store",
    "create_server",
    "run_server",
]
