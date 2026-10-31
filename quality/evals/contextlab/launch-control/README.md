# Launch Control — a Context Lab suite

The competition test: does an ICM folder (contracts/) help a model apply rules it already has?

- **Control:** `all` / `selected` get the rulebook, sensors, waivers and telemetry.
- **Treatment:** `all+contracts` / `selected+contracts` get exactly the same, plus contracts/ (identity, the decision
  procedure, two worked examples that are not test cases).
- The answer key is in tasks.yaml and never enters a request. Graded by code: verdict, blocking rule ids, and each
  quote must really be in the document it names.

Reproduce: `kbos lab run launch-control --repeats 3` (or `--provider stub` for a free plumbing check). Report every
tie and regression; a rerun after editing contracts/ is a new lab id, never a replacement.
