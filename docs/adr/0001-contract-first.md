# ADR 0001: Contract-first models

## Decision
Define shared request, response, diff, and telemetry models in `contracts` and make all other layers consume them.

## Rationale
- keeps shapes stable
- reduces duplicate schema logic
- makes tests durable
- allows GUI, harness, and SUT to share a canonical source of truth

## Consequences
- every new interface shape starts in `contracts`
- downstream modules must adapt to the shared model
