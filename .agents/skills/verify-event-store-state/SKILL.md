---
name: verify-event-store-state
description: Exhaustively check pending-write, flush, and availability state in the event stores; use when changing store persistence or flush behavior.
---

# Event-store state verification

Use this check when changing `sut/store.py`, especially `InMemoryEventStore.write`, `InMemoryEventStore.flush`, `DbApiEventStore.write`, `DbApiEventStore.flush`, availability handling, or code that depends on their pending/committed counts.

## Property and risk

Every accepted write remains present exactly once; an unavailable store rejects writes without changing its rows; `flush()` returns the number of pending rows and moves all of them to committed state. Losing rows or reporting an incorrect flush count can mislead clients and diagnostics about persisted marketing events.

## Run

From the repository root, run:

```bash
uv run --frozen python -m scripts.verify_store_state
```

The command uses the repository-pinned Python through `uv` and needs no external service or optional dependency.

## Scope and interpretation

`scripts/verify_store_state.py` executes the real `InMemoryEventStore` and the real `DbApiEventStore` backed by in-memory SQLite. For each backend, it checks all 3,906 traces of zero through five operations from: committed write, pending write, flush, set unavailable, and set available. After each operation it compares the implementation with a small reference state and checks row conservation, payload preservation, snapshot counts, and availability. A failed write must raise `StoreUnavailableError` and leave the state unchanged.

When the check fails, the assertion includes the backend and shortest failing trace within this enumeration. Read `write-committed` and `write-pending` as calls to `write(..., pending=False/True)`, and `offline` / `online` as calls to `set_available(False/True)`. First decide whether the implementation violates the stated property or the reference model no longer matches an intentionally changed contract. Do not expand or weaken the model just to make a failure pass; update it only after confirming the intended behavior from the code and contract.

## Limits

This is bounded exhaustive checking of sequential public-method calls, not a proof of unbounded behavior. It does not enumerate thread schedules, process crashes, MySQL server/network failures, or payloads beyond the small generated shape. SQLite exercises the DB-API implementation but is not a substitute for the optional MySQL integration test.

## Coverage record

- Code covered: `sut/store.py` — `InMemoryEventStore.write`, `InMemoryEventStore.flush`, `InMemoryEventStore.set_available`, `InMemoryEventStore.snapshot`, `InMemoryEventStore.rows`; and the corresponding methods on `DbApiEventStore`.
- Verification: `scripts/verify_store_state.py`.
- Sync commit: `e128e9cb40790c9da671dbb88b28d476d0a0432d` — this is the commit at which the coverage and reference state were checked against the implementation.

When covered code changes, inspect the implementation and adjust the trace operations or reference state if needed. Move the sync commit forward only after confirming that the verification still describes the code at the new commit. See `/maintain-formal-verification-skill` for help with that update.