---
id: M64
title: Local really means local, plus launch readiness — demo script, a PyPI build that works, a benchmark baseline
status: review
updated: 2026-11-01
---
# M64 — Local really means local, and launch readiness

## Goal
- Make "privacy: local" true.
- Get KBOS ready to show (a 60-second demo), to install (a PyPI package that works without the repo), and to compare
  (a reference row in the trust benchmark).

## Deliverables
- **Local really means local:**
  - `privacy.outbound(settings, name)`: under `local` every connection (telegram, whatsapp, google, calendar feeds)
    is off unless named in `[privacy] local_allow`.
  - Gated at the choke points:
    - `notify.enabled` (Telegram alerts);
    - `storage_remote.store.enabled` / `RemoteStore._require` (Telegram backups);
    - `whatsapp.send_text` / `handle_webhook`;
    - `google.access_token` (Calendar, Docs);
    - `calendar.list_events` (ICS feeds, Google).
  - `privacy.leaves_machine` lists every active connection, so the notice in setup, doctor, Settings and
    `/api/config` never says "nothing leaves" while something does. Under local with an exception, it says
    "except the connections you allowed".
  - The owner's install keeps `local_allow = ["telegram"]`.
- **Demo:** `ops/scripts/demo_trust.py` (a clean made-up install, the 6-shot story, `--serve`) and
  `docs/demo-script.md` (the shot list).
- **PyPI:**
  - `paths.SHIPPED` / `BUNDLE` / `USER_CONFIG_DIR`: shipped files come from the repo, or from `kbos/_bundle` in an
    installed package. Your settings, `.env` and data always live where you run `kbos`.
  - `ops/scripts/build_release.py` bundles tracked files plus the built dashboard, builds, runs `twine check` and
    cleans up.
  - `pyproject` uses an SPDX license and the README as the long description.
  - `docs/operations/release.md`.
- **Benchmark baseline:** `trustbench.KeepEverythingAdapter`, `kbos trustbench --baseline`, in the README and in
  `docs/benchmark.md`.

## Measured
- Baseline (keeps everything): held-out 11/32 (34%). It recalls 8/8 but returns 25/25 planted instructions and
  20/25 old values. KBOS at review: 25/32 (78%).
- The wheel installs in a fresh venv:
  - `install` writes settings, `.env` and data next to you;
  - `doctor` reports the dashboard built and the version;
  - `serve` answers;
  - `ask` answers;
  - `twine check` passes;
  - no private file is in the wheel.

## Acceptance test
- `quality/tests/unit/system/test_privacy_local.py` (4) and eval `privacy-local-blocks-outbound`.
- The demo script runs end to end on a temp folder.
- The release build and the fresh-venv install above.
