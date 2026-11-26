---
id: M54
title: Safety nets
status: review
updated: 2026-10-31
---
# M54 — Safety nets

## Goal
Close four gaps from the owner's notes: AI-written code merged without review, agent mistakes nobody records (so
they repeat), client data leaving the building, and every job sent to one model with nobody checking its license.
The first fixes came from an outside "gap pack"; they're built into KBOS instead of sitting beside it.

## What changed
- **Mistake log:**
  - Migration `0031_failures.sql`, `memory/procedural/failures.py`, `kbos failures`.
  - Written automatically on a rejected or sent-back report, a revise, a turned-down spec, 👎 with a correction
    (typed or spoken), a rejected claim, and "less of this" (cosmetic, never promoted).
  - Sleep promotes a mistake seen twice (or one of severity 4+) to `R-NNN`: a proposed lesson plus a draft eval case
    in `data/rules/`, which `kbos eval run` loads once it is marked `ready: true`. A nudge says when rules are waiting.
- **Code review that fails closed:**
  - `review/` (`kbos review`, `--sign-off`, `--install-hook`), prompt `factory/config/review/prompt.md`, local model
    by default.
  - GitHub: `.github/workflows/ai-review.yml` + `ops/scripts/ai_review.py` + `sensitive_gate.py`.
  - The CI secret scan, `ops/scripts/scan_secrets.py`.
- **Data classes:**
  - `[privacy] default_class / client_projects / client_connectors / cloud_ok_clients`.
  - `Settings.provider_allowed(name, data_class)`, `privacy.data_class / cloud_ok / local_provider`.
  - The answer path answers locally (or refuses) when client data would reach a cloud model.
  - `[budget] hard_daily_usd` moves chat to local too.
- **Licenses and policy:** `factory/config/policies/model-licenses.csv` (every field VERIFY) with a doctor line, and
  `model-routing.yaml`.
- **Borrowed from a small standalone knowledge base:** more key patterns (AWS, GitHub, Slack, Google tokens, Hugging
  Face, JWTs, private keys, passwords in URLs), masked titles, and login mail never stored.
- **Docs:** `docs/concepts/safety-nets.md`, `docs/business/` (client data disclosure, buyer checklist).

## Corrections to the gap pack
- Unlabeled data counts as `internal`, not `restricted`: restricted by default would stop every cloud answer in
  hybrid mode. Configurable.
- Mistake logs are never sold: they describe clients' business.
- The secret scan uses key-shaped patterns only (`looks_like_key`); every `token = ...` line in code isn't a leak.

## Verify
- [x] `quality/tests/unit/system/test_safety_nets.py`; full pytest, evals (stub), ruff, ICM, secret scan
- [ ] `kbos review` with the owner's local model on a test diff (an f-string SQL query must block)
- [ ] The GitHub check, once the public copy is on GitHub
