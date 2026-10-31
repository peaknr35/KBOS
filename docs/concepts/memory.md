# Memory

KBOS's memory works like a small cognitive loop: it keeps what happened apart from what it knows, remembers how to
do things separately from facts, and only trusts what has evidence and your approval. The code has one folder per
kind of memory (`app/src/kbos/memory/`); the loop's stages are written down in `factory/workflows/memory-loop/`.

## Five kinds of memory
| Kind | What it holds | Tables | Code |
|---|---|---|---|
| Working | what's in mind for this task: the recall packet, evidence, lessons | the context manifest (an artifact per run) | `context/compiler.py`, `memory/working/` |
| Episodic | what happened: each attempt, what code observed, your feedback in your words, the agent's guess kept apart | `episodes` (append-only) | `memory/episodic/` |
| Semantic | what's known: facts, preferences, decisions, threads, claims | `memories`, `memory_sources`, `claims`, `decisions` | `memory/semantic/` |
| Procedural | how to do things: lessons, objectives, skills | `lessons`, `skills` | `memory/procedural/` |
| Metamemory | decisions about memory: what's worth keeping, how much to trust it, which layer failed | (rules in code) | `memory/metamemory/` |

Also stored, but not memory: the conversation archive (`messages`, each answer with its `trace`), run records
(`runs`, `tasks`, `events`, `artifacts`) and knowledge (`documents`, `chunks`).

## The loop
```
online:      observe → retrieve → act → evaluate → record
background:  consolidate (sleep) → validate (your approval) → trusted memory feeds retrieve
```
**Record everything, gate promotion.** Episodes are written automatically; nothing an agent inferred becomes a fact
or a rule until it has evidence, a test and your approval (stage 07).

## Admission (`memory/metamemory/admission.py`): what of what you say is worth keeping
Returns one of `accept · propose · reject · duplicate · conflict`.
- Explicit `remember …` / `kbos remember` → **accept**. A correction (👎 "Correct it", `kbos feedback … bad "…"`) is
  saved as an explicit fact from you and replaces the memory about the same subject.
- Stated preferences, commitments, decisions, durable facts about you → **accept** (`[memory] auto_accept = true`), or
  **propose** when it's off.
- Transient chatter, questions, greetings → **reject**. Secrets → **reject**, always.
- Same content already active → **duplicate** (a source is added, confidence is not raised).
- Contradicts an active memory without a stronger source → **conflict** (both kept, flagged).
- Assistant output never becomes a fact about you.

## Provenance
Every memory has ≥ 1 `memory_sources` row. A correction creates a new memory with `supersedes = old.id`; the old one
becomes `superseded`: kept as history and recalled only for a question about the past (see Recall). `forget` hides;
`purge` deletes the memory and everything derived from it, including its id in episodes.

## Recall (`memory/retrieval/recall.py`)
A **token-bounded packet** (default 600 tokens): pinned → the 3 newest preferences → matches → linked memories. The
model sees a few relevant lines, not your whole history.
- **Profiles:** `answer` (chat, researchers): broad. `act` (writers, tool roles): preferences, constraints and skills.
- **It can say "nothing reliable":** a keyword match must share `[memory] recall_min_coverage` (a third) of the
  request's key terms (two matching terms always count). When nothing clears it, the packet abstains and the answer
  says memory had nothing.
- **Only what applies here** (M32). A memory that matches can still be left out, and the answer's trace and the Ask
  screen say why:
  - `scope`: it belongs to another project or client;
  - `expired` / `not_yet`: outside its `--from` / `--until` dates (`kbos remember … --until 2026-12-31`);
  - `superseded`: a newer memory replaced it.

  Lessons are checked the same way against their `applies_when` and `exceptions`.
- **History when you ask for it.** A question about the past ("what was the fee before", "how has it changed") also
  gets the replaced versions, marked `OLD` with the date they were replaced. Any other question sees only the current
  value. The history is kept, but it's not mixed into current answers (*What Should an Agent Forget?*, arXiv
  2609.10263).

The evidence packet for documents works the same way:
- passages are picked for what they add to the ones already chosen, so three copies of one fact don't crowd out the
  passage that completes the answer (*Recall What Is Missing*, 2610.15642);
- question terms nothing covers are listed, so the answer says which part your notes don't support;
- a wiki page that only repeats the source it was compiled from is dropped. One that adds something stays, labelled
  as the same source (*Memory Echo*, 2610.17763).

## Learning from outcomes (`memory/loop/reconsolidate.py`)
Memories recalled together are **not** linked just for that: co-retrieval is not proof they belong together.
- After 👍 (or a passed run), links among the memories that answer used grow, and each counts as having helped.
- After 👎, those links shrink, the memories count as having hurt, and get a "may be out of date" mark; sleep turns a
  trusted one that keeps hurting into a review insight.
- Content is never changed by learning: only links, counters and marks. How KBOS learns overall: [learning.md](learning.md).

## Today briefing
`kbos today` / the Today screen: recent memories, open threads, blocked runs and questions, lessons to review (with
their evidence and test), today's calendar, and one suggested focus.
