---
id: M60
title: Trust you can check — source links, edit-and-keep, re-confirm, provenance, export, privacy notice
status: review
updated: 2026-11-01
---
# M60 — Trust you can check

## Goal
Make the positioning true: **the memory layer for your AI tools that shows its sources, can be corrected, and only
remembers what you approve.** Every gap found in the trust review gets a fix and a check that proves it.

## Deliverables
- **Trust health**: `memory/metamemory/health.py`, `kbos memory health`, `GET /api/memory/health`. Read-only counts:
  no source, low trust, open conflicts, waiting proposals, unconfirmed, replaced in 30 days.
- **Source links**: `memory/semantic/origins.py` turns each source into words plus a link (conversation message,
  memory, card, run). It feeds `store.why`, `GET /api/memory/{id}` and `/why`, `GET /api/messages/{id}`, the review
  queue, and the CLI `why`. MCP `recall` lines say who said it, trust, confidence and valid dates.
- **Review inbox**: `Memory.edit_and_approve` (your wording goes through the gate as your own statement; the proposal
  becomes history and its sources carry over), `Memory.reject`. API `POST /api/memory/{id}/edit|reject`, CLI
  `kbos memory edit|reject`. Dashboard Memory → **Review**: Keep / Edit & keep / Reject, and Keep old for a conflict,
  shown side by side.
- **Re-confirm old facts**: migration `0038_confirmed_at.sql` (backfilled for kept high-trust memories);
  `memory/metamemory/confirm.py`; `[memory] confirm_after_days = 180` (0 = off). The clock is set when you state,
  repeat, approve, resolve or confirm a memory. Surfaces: `kbos memory confirm [id]`, `GET /api/memory/still-true`,
  `POST /api/memory/{id}/confirm`, a "Still true?" section in `kbos today`, the dashboard **Still true?** tab, and
  recall lines marked "unconfirmed since <date>". Nothing is hidden or decayed.
- **Provenance on every answer**: `knowledge/provenance.py`. Lists memories used (with who said them), memories left
  out with the reason (replaced, out of scope, out of dates, disputed, waiting for approval), documents cited and read,
  passages left out (judge: not relevant / injection, wiki echoes), and passages flagged for instruction-like text
  (seen by the model only as data). The judge
  filter now keeps the ids and titles of what it drops. The record is stored in the trace and sent in `done`.
  Surfaces: `kbos ask --why`, MCP `ask`, `GET /api/answers/{id}/provenance`, and "How this answer was made" on the
  Ask screen.
- **Export you own**: `memory/export.py`, `kbos memory export --format json|md`, `GET /api/memory/export`. The JSON
  file and the Markdown folder (one file per memory, frontmatter with sources and history) both come back exactly
  through `kbos import-memory`.
- **Privacy notice**: `privacy.leaves_machine` / `notice`, shown at `kbos install` (a fresh install asks
  local / hybrid / cloud, default hybrid), in `kbos doctor`, and on the Settings screen.
- **MCP first**: the README quick start, START-HERE and `kbos install`'s next steps put "connect your AI tool" first.

## Gap checklist (each closes only with its proof)
| Gap | Proof |
|---|---|
| Sources showed an ID, not a link | eval `memory-source-links`; test `test_a_chat_source_links_to_its_message…` |
| Inbox couldn't edit before keeping | evals `review-edit-and-keep`, `review-reject` |
| Nothing asked to re-confirm old facts | eval `confirm-old-fact` |
| Answers didn't say what they used or left out | eval `answer-provenance`; tests on injection and waiting proposals |
| No export | eval `memory-export-roundtrip` (JSON and Markdown) |
| Quick start led with the dashboard | README, START-HERE, `kbos install` |
| MCP recall had no source or trust | eval `mcp-recall-shows-source` |

## Honest notes
- With no judge (no TypeSafe key), a passage with instruction-like text is not dropped. It is shown to the model
  marked as data and listed as "flagged" with that reason. Its facts can still be cited. With the judge on, it is
  dropped or stripped, and then listed as "left out".
- The trust system was tested on the clean customer install. The owner runs `kbos memory health` on the personal set.

## Out of scope
The benchmark against other memory systems (M61). Encryption at rest and the dashboard layout (M62).
