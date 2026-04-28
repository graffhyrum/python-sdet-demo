from __future__ import annotations

from datetime import datetime, timedelta, timezone
from random import Random
from uuid import UUID, uuid4

from contracts import EventType, FailureMode, IngestRequest, MarketingEvent


_EVENT_TYPES = (
    EventType.IMPRESSION,
    EventType.CLICK,
    EventType.CONVERSION,
    EventType.UNSUBSCRIBE,
)

_CHANNELS = ("web", "email", "paid-social", "sms")
_SOURCES = ("ads-api", "crm-sync", "webhook")


def build_marketing_event_batch(*, seed: int, count: int, batch_id: UUID | None = None) -> tuple[MarketingEvent, ...]:
    rng = Random(seed)
    batch = batch_id or uuid4()
    start = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    events: list[MarketingEvent] = []
    for index in range(count):
        event_id = UUID(int=rng.getrandbits(128))
        occurred = start + timedelta(minutes=index)
        events.append(
            MarketingEvent(
                event_id=event_id,
                batch_id=batch,
                sequence_number=index,
                event_type=_EVENT_TYPES[index % len(_EVENT_TYPES)],
                campaign_id=f"cmp-{100 + (index % 7)}",
                customer_id=f"cust-{1000 + index}",
                occurred_at=occurred,
                received_at=occurred + timedelta(seconds=2),
                source_system=_SOURCES[index % len(_SOURCES)],
                channel=_CHANNELS[index % len(_CHANNELS)],
                attributes={"fixture_seed": seed, "ordinal": index},
            )
        )
    return tuple(events)


def build_ingest_request(*, seed: int, count: int, failure_mode: FailureMode = FailureMode.NONE) -> IngestRequest:
    events = build_marketing_event_batch(seed=seed, count=count)
    return IngestRequest(
        request_id=UUID(int=Random(seed).getrandbits(128)),
        idempotency_key=f"idem-{seed}-{count}",
        source_system="gui",
        pipeline_version="1.0",
        submitted_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
        events=events,
        failure_mode=failure_mode,
    )
