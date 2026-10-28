# memory/ — selective long-term memory (also usable as a standalone library)

## Purpose
Decide what is worth keeping, keep it with provenance, and recall a small token-bounded packet for any LLM.
Rules and rationale: `docs/concepts/memory.md`.

## Start here
- `__init__.py` — `Memory`: `remember`, `observe`, `correct`, `approve`, `resolve_conflict`, `forget`, `recall`,
  `today`, `save_skill`. The **only** writer of `memories` / `memory_sources`.

## File map
| File | Owns |
|---|---|
| `policy.py` | Deterministic admission: explicit / preference / fact / decision / thread; secrets rejected |
| `recall.py` | pinned + the newest 3 preferences (`PREFERENCE_FLOOR`) + FTS / semantic matches + synapse-linked memories → `RecallPacket(text, ids)` within the token budget; profiles `answer` (broad) vs `act` (narrow + skills) |
| `claims.py` | Claims (>= 2 independent memories agree), approval gate, contradictions → insights, versioned releases + rollback, purge cascade |
| `importers.py` | Seed memory from a Claude memory export or a Perplexity data export (`kbos import-memory <folder> [--dry-run]`): bullets/Memory sheet/profile → memories (trust medium), threads → knowledge docs, your questions → `observe` (policy only) |
| `decisions.py` | Decision records (`decisions` table): conclusion, assumptions, flips_if, review date; `due()` for sleep + briefing; `outcome()` → a memory linked back (source `decision:<id>`); a run with deliverable `decision` leaves a draft (`decided_by kbos`) to `confirm()`. `kbos decide`, MCP `decide`/`decisions` |
| `briefing.py` | `today` briefing + text renderer used by `kbos today` |

## Invariants
- Assistant output is never passed to `observe()` — only the user's words become user facts.
- Duplicates add a source, never confidence (Memory Echo).
- Implicit contradiction → `conflict` (both kept). Only an explicit statement or correction supersedes.
- Corrections keep lineage (`supersedes`). `forget` hides; `forget(purge=True)` deletes the memory AND its synapses,
  insights, claims, and its trace in every release (`claims.forget_memory`).
- Trust = who wrote it (`policy.trust_for`): you high · KBOS/Claude/lessons medium · workers/documents low. A repeat by a
  higher-trust author raises trust (never confidence). The gate refuses `temp:` notes, questions (unless `thread`), and
  low-trust writes that look like injected instructions.
- Claims never edit memories. Approved = not contradicted + sources unchanged + no low-trust source; else needs_review.
  Recall appends matching claims from the ACTIVE release only.

## Use from another app
`from kbos.memory import Memory; m = Memory.open("data/kbos.sqlite")` — or the REST API (`/api/memory/*`)
via the TypeScript client in `app/packages/kbos-memory-js`.

## Verify
`pytest quality/tests/unit/test_memory.py`
