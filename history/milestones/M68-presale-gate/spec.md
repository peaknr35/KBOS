---
id: M68
title: Pre-sale gate — fix the 5 audit blockers, KBOS Slim Core, proprietary license
status: review
updated: 2026-11-03
---
# M68 — Pre-sale gate

## Goal
Before any launch spend or pitch to a regulated firm, the five blockers from the revenue-first audit pass, each one
backed by a test anyone can run. A default install shows only the trusted-memory core.

## Deliverables
- **1. Routing (13/13 cited):** `knowledge/intent.py`.
  - A greeting before a question, "tell me about / explain the X" and three-word queries search the documents when
    they cover them.
  - A broken search index fails open.
  - "No projects" is not cached.
  - The Harbor fixture is `quality/evals/fixtures/harbor.yaml`. Test: `test_harbor_routing.py`.
- **2. No blank first answer:** `knowledge/answer.py`, `providers/openai_compat.py`, `api/routes_chat.py`, `web/src/store/chat.ts`.
  - An empty reply falls back to the next model; the small-talk path falls back too.
  - A thinking-only reply is an error.
  - Every stream ends in done or error.
  - `ops/scripts/fresh_install_check.py` and `test_fresh_install.py`.
- **3. Local means local:** `privacy.outbound` now also gates the update check, Google sign-in, NotebookLM (now a
  network connector), a remote sandbox and Hugging Face model downloads. Test: `test_privacy_strict_local.py`.
- **4. Memory probe 9/9:** `test_memory_probe.py`; eval cases `memory-probe-*.yaml`.
  - The `primary_residence` slot and a `polarity` column (migration 0043).
  - A stated change or a clean preference flip closes the old fact; an unexplained one stays DISPUTED until resolved.
  - `recall(as_of=…)`.
  - `auto_accept` defaults to False (the template stays at `review`).
  - A secret-revealing instruction is `quarantined`.
- **5. KBOS Slim Core:** `features.py`, `[features] addons`, ADR 0010, `docs/concepts/add-ons.md`.
  - Crew, council, board, loop, wiki, voice, brain, graph, Context Lab, WhatsApp and Telegram are off by default and
    frozen until 2027-01-30, gated in the API, loops, CLI, MCP and dashboard. Test: `test_slim_core.py`.
  - README and START-HERE are rewritten around the core.
- **License:** proprietary, all rights reserved (`LICENSE`, `pyproject.toml`, `kbos-memory-js`).
- **Also:** `founder/` (gitignored except its CONTEXT.md) holds the business plan and the gate scorecard. Unknown
  `/api/` paths answer 404 instead of the dashboard page.

## Out of scope (next)
- A side-by-side benchmark against Mem0, Letta and the built-in Claude/ChatGPT memory.
- An always-on hosted memory bridge.
- The "Client Profile" install (backup and tested restore).
- Code signing and the `kbos.dev` pre-sale.

## Acceptance test
```
.venv/bin/python -m pytest -q quality/tests/unit/test_harbor_routing.py quality/tests/unit/test_memory_probe.py \
  quality/tests/unit/test_privacy_strict_local.py quality/tests/unit/test_slim_core.py quality/tests/integration/test_fresh_install.py
python ops/scripts/fresh_install_check.py --provider <your local model>
kbos trustbench --level review        # held-out 29/36, dev 70/76 (unchanged from ADR 0009's report)
```

## Human check
The owner runs `fresh_install_check.py` with their real local model (the stub only proves the plumbing), watches the
60-second demo (`ops/scripts/demo_trust.py --serve`), and sets `status: done`.
