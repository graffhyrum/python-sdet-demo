# ADR 0002: Demo-sized SUT with SQL-oriented seams

## Decision
Use a small fake marketing pipeline with deterministic transformations, trace IDs, and a storage abstraction that can be backed by SQL-oriented persistence.

## Rationale
- demonstrates release-validation patterns without production complexity
- keeps the repo portable and easy to run
- leaves a seam for a MySQL adapter

## Consequences
- the current implementation stays lightweight
- the design still reflects SQL-backed validation workflows
