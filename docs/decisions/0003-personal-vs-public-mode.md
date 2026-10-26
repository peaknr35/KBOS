---
id: 0003
status: accepted
date: 2026-10-24
---
# 0003 — Personal mode stores everything; public mode stores nothing

## Context
The owner wants everything persisted on their own server. People who clone KBOS from GitHub, or a
hosted demo, must be able to bring their own key without the server keeping it.

## Decision
- `KBOS_MODE=personal` (default): keys come from `.env`; conversations, runs, memory, knowledge persist in SQLite.
  The API is protected by `KBOS_API_TOKEN` (required unless bound to localhost only).
- `KBOS_MODE=public`: server-side keys are **never** read. Each request carries `X-Provider-Key` (and `X-Provider`).
  Only stateless endpoints are enabled: `/healthz`, `/readyz`, `/api/research/stream`, `/api/chat` (no history), `/api/compare`.
  Keys are redacted from logs by `kbos.logging_setup.RedactingFilter` and are never written to disk.
- A durable run cannot resume after restart with a key that was never stored, so durable runs/workers exist only in personal mode.

## Consequences
- Public mode has no memory or knowledge base; it is a deep-research demo. Documented in `docs/security.md`.
