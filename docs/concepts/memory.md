# Memory

## Five storage categories (settles "store everything" vs "only what's useful")
| Category | Tables | Written by |
|---|---|---|
| Conversation archive | `conversations`, `messages` | chat service (always, personal mode) |
| Run records | `runs`, `tasks`, `events`, `artifacts` | runtime |
| Personal memory (selective) | `memories`, `memory_sources` | **only** `memory/service.py` |
| Knowledge sources | `documents`, `chunks` | `knowledge/ingest.py` |
| Skills (procedures) | `skills`, `skill_versions` | approved via dashboard/CLI |

## Admission policy (`memory/policy.py`) — decides what is worth keeping
Returns one of `accept · propose · reject · duplicate · conflict`.
- Explicit `remember …` / `kbos remember` → **accept**.
- Stated preferences, commitments, decisions, durable facts about the user → **accept** (default `auto_accept = true`),
  or **propose** for your approval when `[memory] auto_accept = false`.
- Transient chatter, questions, greetings → **reject**.
- Looks like a secret (API key, password, token) → **reject**, always.
- Same normalized content already active → **duplicate** (confidence is *not* increased — Memory Echo).
- Contradicts an active memory of the same kind/subject without a stronger source → **conflict** (both kept, flagged).
- Assistant output alone never becomes a user fact.

## Provenance
Every memory has ≥1 `memory_sources` row (`user`, `message`, `document`, `run`, `memory`).
A correction creates a new memory with `supersedes = old.id`; the old one becomes `superseded` (kept for lineage).
`forget` sets `forgotten` and removes it from search; `purge` hard-deletes it and its sources.

## Recall (`memory/recall.py`)
FTS5 + recency + pinned boost → a **token-bounded packet** (default 600 tokens). This is the cost saving:
the model sees a few relevant lines, not your whole history. Retrieval profiles:
- `answer` (chat, researcher): broader packet, preferences + facts + relevant threads.
- `act` (writer, tool-executing roles): only preferences/constraints and applicable skills.

## Today briefing
`kbos today` / Today screen: recent memories (7d), open threads, blocked runs and pending questions,
today's calendar, and one suggested focus.
