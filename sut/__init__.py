"""Fake marketing event pipeline SUT."""

from .fixtures import build_ingest_request, build_marketing_event_batch
from .mysql_adapter import MySQLSettings, create_mysql_connection, create_mysql_store
from .pipeline import MarketingEventPipeline
from .store import DbApiEventStore, EventStore, InMemoryEventStore, StoreUnavailableError, StoredRow

__all__ = [
    "DbApiEventStore",
    "EventStore",
    "InMemoryEventStore",
    "MarketingEventPipeline",
    "MySQLSettings",
    "StoreUnavailableError",
    "StoredRow",
    "build_ingest_request",
    "build_marketing_event_batch",
    "create_mysql_connection",
    "create_mysql_store",
]
