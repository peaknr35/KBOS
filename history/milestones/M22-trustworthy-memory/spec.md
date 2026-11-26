---
id: M22
title: Memory you can trust (claims need your voice, learn from use, scopes, durability)
status: review
updated: 2026-10-28
---
# M22 — Memory you can trust

## Goal
A second, deeper audit of how KBOS's memories connect, using the concepts in ICM-Memory-Agent (scoping, "retrieval
must not cause learning", delayed-recall and pattern-separation evals, "knowledge is evidence, never memory") and
Validryn (atomic writes, process-tree timeouts, exact approvals), and the remaining items from the first audit.

## Deliverables
- Claims need at least one high-trust (your) source; AI-only claims → `needs_review`; vouching promotes; approved-before
  claims are re-checked (`memory/claims.py`). Board results are low trust (`policy.TRUST_BY_SOURCE["board"]`).
- Synapses: only memories that matched the request wire together, and only for answers that cited evidence
  (`RecallPacket.matched_ids`, `mark_recalled(matched=)`); unused synapses fade and the weakest are pruned
  (`sleep.decay`); sleep pairs via an inverted keyword index over the newest 1,000 + 200 random older memories, with
  per-step timings.
- Scopes: `global` + the request's scope in recall; `--scope` / MCP `scope`; board runs use `**Scope:** project:<p>`.
- Non-English admission via the cheap model (`[memory] llm_admission`).
- `storage/atomic.py` for every in-place rewrite; `computer.actions.run_tree` (process-tree kill, output cap).
- No token in URLs: `POST /api/link` signed links (one path, once, 10 min); dashboard `useSignedUrl`.
- react-router-dom 7.18.5 (0 npm advisories); ruff config + CI lint step; lint hygiene fixes.
- Eval cases: memory-delayed-recall, memory-pattern-separation, memory-scope-isolation, memory-ai-claims-need-you.

## Acceptance test
`quality/tests/unit/memory/test_memory_trust.py`, `test_durability.py` pass; `ruff check app/src` clean; `kbos eval run` on the
stub passes all 18 cases.

## Human check
Owner runs `kbos sleep` (fast), reviews the claims that went back to review (`kbos claims list --status needs_review`:
approve the true ones, reject the rest), and sets `status: done`.
