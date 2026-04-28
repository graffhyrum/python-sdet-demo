# Marketing Event Validation Platform PRD

## Problem Statement

I want a GitHub portfolio project that demonstrates mid-senior SDET skills aligned with the job description: Python automation frameworks, SQL-backed data validation, contract-first testing, release validation, and observability. The current repository is only a sample script, so I need a realistic monorepo that looks and behaves like a production-quality testing platform rather than a toy demo.

## Solution

Build a Python-only monorepo with four major parts:

- a shared contracts package that defines API and payload shapes
- a fake SUT that simulates a marketing event pipeline
- a test harness that validates contracts, data, and release behavior
- a web GUI that starts/stops the system and shows live results

The system should be traceable and observable end-to-end, with structured logs, metrics, and traces visible from the GUI. The SUT should be intentionally small but realistic, and the harness should validate the API contract and data outcomes instead of internal implementation details.

## User Stories

1. As a hiring manager, I want to see a realistic Python SDET project, so that I can judge the candidate’s ability to design automation for data-heavy systems.
2. As a recruiter, I want the project to match the job description closely, so that the portfolio signals relevant experience immediately.
3. As a developer, I want one repository to contain the SUT, harness, and GUI, so that the system is easy to understand and demo.
4. As a reviewer, I want a shared contract package, so that request and response shapes are defined once and enforced everywhere.
5. As a reviewer, I want the SUT to expose a small public API, so that the interface stays stable and testable.
6. As a reviewer, I want the harness to validate the API contract, so that tests focus on behavior rather than implementation details.
7. As a reviewer, I want the harness to run static analysis before runtime tests, so that obvious issues fail fast.
8. As a reviewer, I want unit tests to come before integration tests, so that pure logic is isolated from system dependencies.
9. As a reviewer, I want integration tests to run against MySQL, so that SQL behavior is exercised realistically.
10. As a reviewer, I want end-to-end tests to compare pre- and post-change data, so that release regressions are visible.
11. As a user, I want to start the whole demo from the GUI, so that I do not need to run multiple commands manually.
12. As a user, I want to stop the whole demo from the GUI, so that I can reset the environment cleanly.
13. As a user, I want to seed deterministic fixtures, so that validation runs are reproducible.
14. As a user, I want to regenerate fixtures with synthetic generators, so that the static fixtures are explainable and repeatable.
15. As a user, I want to run a specific validation suite from the GUI, so that I can focus on one test tier at a time.
16. As a user, I want to run a release simulation, so that I can see pre/post behavior across SUT versions.
17. As a user, I want the GUI to show the latest run summary, so that I can quickly see whether the system passed.
18. As a user, I want the GUI to show logs, metrics, and traces, so that I can trace failures across the system.
19. As a user, I want the GUI to show row-count and column-level diffs, so that I can understand data drift quickly.
20. As a user, I want sampled mismatches and drilldown queries, so that I can investigate failures without leaving the app.
21. As a user, I want the SUT to support controlled failure modes, so that I can prove the harness catches schema drift, duplicates, and delayed writes.
22. As a user, I want the SUT to emit request IDs and pipeline stage status, so that each run is traceable.
23. As a user, I want a MySQL-backed persistence layer, so that SQL comparisons are realistic.
24. As a user, I want the project to use only Python, so that the stack stays aligned with the job requirements.
25. As a user, I want the project to avoid implementation-detail-heavy tests, so that the suite remains durable as internals change.
26. As a user, I want the architecture to be split into deep modules, so that each module has a small interface and a lot of useful behavior behind it.
27. As a user, I want the contracts, SUT, harness, and GUI to have clear seams, so that each part can evolve independently.
28. As a user, I want CI to run linting, type checking, and tests, so that the project looks production-ready.
29. As a user, I want CI artifacts published for runs, so that results can be reviewed outside the terminal.
30. As a user, I want local Docker Compose orchestration, so that the whole demo can be launched with a single repeatable workflow.
31. As a user, I want the project to document architecture decisions, so that future changes do not re-litigate the same boundaries.
32. As a user, I want the project to include a concise README and PRD, so that the purpose of the repo is obvious to a viewer.
33. As a user, I want the fake SUT to model marketing events, so that the demo feels like a real data pipeline rather than a generic API.
34. As a user, I want the event pipeline to include normalization and enrichment, so that SQL joins and validation logic have something meaningful to inspect.
35. As a user, I want a safe diagnostics endpoint, so that I can observe system health without exposing internals.
36. As a user, I want the project to handle concurrent operations gracefully, so that the GUI does not become fragile during demos.
37. As a user, I want the project to behave sensibly when MySQL is unavailable, so that failure handling is visible and understandable.
38. As a user, I want zero-event and large-batch cases covered, so that boundary conditions are not ignored.
39. As a user, I want the harness to produce normalized reports, so that results are consistent across CLI, GUI, and CI.
40. As a user, I want the system to be easy to demo live, so that the project works both as a portfolio artifact and as a technical conversation piece.

## Implementation Decisions

- The repository will be a Python-only monorepo.
- The major modules will be:
  - contracts: shared request, response, event, and error schemas
  - sut: fake marketing event pipeline and public API
  - harness: validation framework and reporting
  - gui: web control plane for the demo
- The contracts package is the source of truth for externally visible shapes.
- The SUT will expose a small HTTP API for ingest, health, and diagnostics.
- The SUT will persist data in MySQL using SQL-oriented access patterns.
- The SUT will include a worker layer to simulate asynchronous transformation and delayed writes.
- The SUT will emit structured logs, metrics, and traces.
- The harness will follow this strategy priority: static analysis, unit tests, integration tests, then end-to-end tests.
- The harness will validate contract shape, response shape, and data correctness through external interfaces.
- The GUI will control the full lifecycle: start, stop, seed, run suites, and inspect output.
- The project will use Docker Compose for local orchestration.
- The project will include controlled failure modes for schema drift, duplicate events, and delayed writes.
- The project will include a docs layer for context and architectural decisions.
- The project will include CI that runs linting, typing, unit tests, integration tests, end-to-end checks, and artifact publication.
- The implementation workflow will start by designing the data model and contract schemas first, because every other module depends on those shapes.
- After the data model is agreed, the work will be split into parallel tracks that can be delegated to subagents: shared data model/contracts, SUT, harness, GUI, Docker/CI, and docs.
- One subagent will own the shared data model definition so the rest of the implementation can consume a stable source of truth.
- Parallel work should preserve clear seams so each subagent can move independently without reworking shared interfaces.

## Testing Decisions

- Good tests will assert external behavior only.
- Tests should verify the API contract, request/response shapes, data diffs, and observable telemetry.
- Tests should avoid asserting private helpers, internal class layout, or implementation detail ordering unless that ordering is part of the public contract.
- Static analysis should run first to catch style and type issues quickly.
- Unit tests should cover pure logic in the harness, SUT transformations, and contract model validation.
- Integration tests should hit the live SUT and MySQL database.
- End-to-end tests should exercise the full demo lifecycle through the GUI or harness CLI.
- Similar testing patterns should follow the repository’s contract-first and behavior-first approach, even though the current repository does not yet contain those modules.

## Execution Plan

1. **Data model subagent**
   - Define the shared domain model for marketing events, ingest requests, validation results, error envelopes, and telemetry references.
   - Produce the canonical contract shapes that every other module consumes.
   - Decide the minimum set of fields needed for deterministic fixtures, diffs, and release validation.

2. **SUT subagent**
   - Build the fake marketing pipeline around the shared contracts.
   - Implement ingest, normalization, enrichment, persistence, worker processing, diagnostics, and failure modes.
   - Keep the public interface small and stable.

3. **Harness subagent**
   - Build the validation framework that enforces contract shape, request/response shape, and data correctness.
   - Implement static analysis, unit tests, integration tests, E2E release checks, and report generation.
   - Focus on external behavior and deterministic comparisons.

4. **GUI subagent**
   - Build the web control plane that starts, stops, seeds, and runs the stack.
   - Surface the latest run summary, diffs, logs, metrics, and traces.
   - Keep the interface simple and operator-friendly.

5. **Infrastructure subagent**
   - Add Docker Compose orchestration, MySQL wiring, and CI workflows.
   - Make the demo reproducible locally and in CI.

6. **Docs subagent**
   - Write the README, context doc, ADRs, and supporting portfolio documentation.
   - Keep the architectural decisions and module boundaries easy to revisit.

The recommended sequencing is: define the shared data model first, then let the other subagents work in parallel behind that contract.

## Out of Scope

- Real business logic for a production marketing platform.
- A full frontend application framework or complex client-side UI.
- Multi-language implementation.
- Cloud deployment or Kubernetes.
- Real user authentication and authorization flows.
- Payment processing, customer identity systems, or external third-party integrations.
- Exhaustive observability backends beyond the demo-friendly logs, metrics, and traces.
- Massive-scale data processing or production throughput guarantees.

## Further Notes

This PRD is intentionally portfolio-oriented. The goal is not to simulate every production concern, but to create a clean, credible SDET demo that highlights Python, SQL, validation, observability, and release support.

The current repository is effectively greenfield, so the PRD assumes new package structure and new implementation modules rather than deepening existing application code.

The recommended execution order is:
1. assign a subagent to define the shared data model and contract shapes
2. break the remaining work into parallel subagent tasks for each module and supporting layer
3. integrate the module outputs at the seams
4. validate the full stack through harness and GUI workflows
