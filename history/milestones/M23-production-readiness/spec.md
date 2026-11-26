---
id: M23
title: Production readiness (company assistant + system design audit, and the fixes that matter now)
status: review
updated: 2026-10-28
---
# M23 — Production readiness

## Goal
Audit KBOS against four checklists: building a company assistant, system design 101, backend 101 and the five ways to
scale a database. Build the fixes that matter for one owner today, and give everything else a named trigger. The full
audit is `docs/operations/production-readiness.md`.

## Deliverables
- **Evals gate every change.**
  - `kbos eval run --strict` and `kbos eval gate` (regression vs the `baseline` run).
  - CI runs the stub suite.
  - A prompt fingerprint is stored with each run; `kbos doctor` warns when prompts changed since the last passing run.
- **Router + cache.**
  - `[models] cheap` / `router`: easy questions go to the cheap model, and the reason is in the ledger
    (`knowledge/router.py`).
  - `answer_cache`: a self-invalidating key, `[cache] answers_ttl_s`, `kbos cache stats|clear`
    (`knowledge/cache.py`, migration 0016).
  - Cache and router shares on the Today and doctor lines.
- **Assistant profile + PII.**
  - `[assistant]` reaches the chat and the run writer/verifier.
  - `policy_flags` for `never_recommend`.
  - `[privacy] mask_pii = off|cloud|all` (`privacy.py`).
- **Observability + limits.**
  - Request ids (`X-Request-ID`, in usage events and logs).
  - `data/logs/kbos.log` (JSON, rotated).
  - `GET /metrics` (owner only).
  - Opt-in prompt capture (`[observability] keep_prompts_days`, pruned by maintenance).
  - Token-bucket rate limits (`[server] rate_per_min`, `heavy_per_min`; `api/ratelimit.py`).
- **The measured bottleneck.**
  - Cold full-text search: the server warms the term index at start; `[cache] preload_fts` is opt-in.
  - Vector-memory guard in `kbos doctor` and `kbos embed`.
- **Eval cases:** profile-no-competitor, profile-stays-on-topic, profile-quotes-policy, privacy-pii-masked.

## Acceptance test
- `quality/tests/unit/knowledge/test_router_cache.py`, `test_profile_pii.py` and `test_observability.py` pass.
- `kbos eval run --provider stub --strict` passes all 22 cases.
- `ruff check app/src` is clean.
