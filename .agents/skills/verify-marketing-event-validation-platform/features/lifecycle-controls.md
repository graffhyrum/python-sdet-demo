# Lifecycle controls

The lifecycle controls let a user start or stop the demo system from the GUI and confirm whether its SUT is available.

## Sub-features

- `lifecycle-start`: start the system from the stopped GUI state.
- `lifecycle-stop`: stop the system and clear active diagnostics.
- `lifecycle-ready`: confirm a newly started system is healthy and available.

## How to get to it (user POV)

- Open the Marketing Event Validation Platform GUI at `http://127.0.0.1:8000/`.
- Choose `Stop` or `Start` in the action row.
- A fresh launch starts the system automatically; `Start` is available for a stopped instance.

## Driving it with Playwright

Preconditions:

- Follow the skill's launch and doctor steps; the browser is on the GUI and `/api/state` reports `started: true`.
- The foreground GUI process belongs to this verification run.

- **Stop.** Record the initial state, choose the `Stop` button, and observe `System stopped` plus the page status `stopped`. `GET /api/state` reports `started: false` and `sut_base_url: null`.
- **Restart.** Choose `Start`. Observe `System started` and page status `started`; `GET /api/state` reports `started: true`, a non-null `sut_base_url`, and `diagnostics.healthy: true`.
- **Proof.** Save before/after accessibility snapshots and a screenshot of the restarted view; record the `lifecycle-stop` and `lifecycle-start` actions and the corresponding state values in `artifacts/verification/<run-id>/actions.md`.

## Gotchas

- `gui.server` starts the SUT before serving the first page, so a fresh page already shows `started`; do not mistake that for the `Start` button having just been exercised.
- The SUT binds to an ephemeral loopback port. Its exact `sut_base_url` changes between starts; assert non-null and healthy rather than a fixed port.
- `Stop` stops the in-memory SUT, not the GUI HTTP server. Close the GUI only by interrupting the foreground process launched for this run.
- Do not drive or stop a GUI process that was already listening before this run.