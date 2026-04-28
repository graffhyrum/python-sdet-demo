"""Fake marketing event pipeline SUT."""

from .fixtures import build_ingest_request, build_marketing_event_batch
from .pipeline import MarketingEventPipeline
from .store import InMemoryEventStore, StoreUnavailableError

__all__ = [
    "InMemoryEventStore",
    "MarketingEventPipeline",
    "StoreUnavailableError",
    "build_ingest_request",
    "build_marketing_event_batch",
]
