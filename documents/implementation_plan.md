# ChartSignal implementation plan

## Official assignment

- Part A requires a Python service with two input adapters, two output renderings, the v1 API, durable audit storage, at least eight automated tests and a one-command reviewer view. Verify against the preserved brief, contract, schemas and fixtures.
- Part B requires a pre-replay expectations commit, both recorded models through the service, reproducible measurements and error analysis. B2 permits a disclosed Qwen replay stand-in. B3 and B4 require a pilot decision and clinician-rating protocol.
- Part C requires a safety and integration memo. The package also asks for mapping, decisions, AI disclosure and time log.

## User implementation plan

- Use Python 3.13, FastAPI, Pydantic, SQLite, pytest, Uvicorn and offline replay. The plan also proposes SQLAlchemy. Use the standard SQLite driver for the two-table audit store and record the trade-off.
- Choose native and FHIR input and CDS Hooks cards alongside native output. Add a prefetch-only patient-view adapter and discovery when feasible.
- Use named configurable profiles, tenant-scoped idempotency, explicit source resolution, fail-closed handling and an accessible reviewer view. Keep project documentation in `documents/` and exact evaluation paths in `evaluation/`.
- Commit milestones, exercise the service and check a clean copy. Keep the package intact in `assignment/`.

## Build order

Commit case-derived expectations. Implement adapters, safety checks, storage and API. Verify with offline tests and the reviewer view. Run both replays and score the results. Write the memos and verify the submission bundle from a fresh checkout.
