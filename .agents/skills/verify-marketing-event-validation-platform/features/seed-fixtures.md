# Seed fixtures

Seeding lets a user generate a repeatable marketing-event fixture batch and inspect the submitted data through the GUI.

## Sub-features

- `seed-count`: generate the requested number of fixture events.
- `seed-deterministic`: use the same seed to generate the same event values.
- `seed-failure-mode`: choose a controlled failure mode for subsequent validation.

## How to get to it (user POV)

- Open the GUI and use the form with the `Seed` button.
- Enter a seed and event count, then choose `none`, `schema drift`, `duplicates`, or `delayed writes`.

## Driving it with Playwright

Preconditions:

- Follow the skill's launch and doctor steps; the GUI reports `started: true`.
- Start from a fresh GUI process so the seed metric is zero.

- **Generate a batch.** In `form[action="/seed"]`, fill `input[name="seed"]` with `23`, `input[name="count"]` with `3`, select `none` in `select[name="failure_mode"]`, and choose `Seed`. Observe `Seed fixture loaded`.
- **Verify the fixture.** Read `GET /api/state`; require `metrics.seeds == 1`, `seed_request` present, and exactly three items in `seed_request.events`. The event attributes include `fixture_seed: 23`; record the state and the submitted values.
- **Proof.** Save the before/after accessibility snapshots and the after-action screenshot, plus the `/api/state` response and action transcript under `artifacts/verification/<run-id>/`.

## Gotchas

- The same field names appear in both Seed and Run forms. Scope all input selectors to `form[action="/seed"]` for this journey.
- A successful banner alone does not prove that the selected count was used; verify the event count in `seed_request.events`.
- Seeding stores a request in memory; it does not persist rows to MySQL or write fixture files.
- The seed drives deterministic event values, but generated IDs tied to the batch may differ; compare event values/attributes, not every UUID.