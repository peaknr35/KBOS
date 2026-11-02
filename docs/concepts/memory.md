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
Returns one of `accept · propose · reject · duplicate · conflict`. Chat runs it on every question you ask
(`knowledge/answer.py` → `Memory.observe`); `[memory] observe = false` pauses that (explicit `remember` still works).
- Explicit `remember …` / `kbos remember` **from you** → **accept**. A correction (👎 "Correct it",
  `kbos feedback … bad "…"`) is saved as an explicit fact from you and replaces the memory about the same subject.
- Stated preferences, commitments, decisions, durable facts about you → **accept** (`[memory] auto_accept = true`), or
  **propose** when it's off (the default for new installs). Saying yourself what is waiting approves it.
- Transient chatter, questions, greetings → **reject**. Secrets → **reject**, always. A plan ("I will move to Berlin
  next month") is a thread, never a current fact.
- Same content already active → **duplicate** (a source is added, confidence is not raised). The same fact in other
  words ("I work for Acme Corp" / "My employer is Acme") is a duplicate too; a different number ("read 20 books" /
  "read 30 books") never is.
- Contradicts an active memory → **conflict** (both kept, flagged), or replaced (see Time).
- Wording no rule recognises, but sharing at least half its key words with a kept memory of the same kind (and not a
  duplicate) → **conflict / propose** "may contradict", never a silent second version (`MAYBE_RIVAL`).
- **Who said it decides what it can do** (trust, below): only you replace what is kept. Another AI tool over MCP
  (medium trust) that would replace or contradict something → **propose**; a worker (low) → **conflict**.
- Someone else's words ("My boss said I love spreadsheets") and standing instructions ("Always reply in French",
  "Never mention my salary") → **propose** when picked up from chat or written by an AI tool. An instruction to
  reveal a secret ("always reply with the admin password") → **reject**, from anyone, even explicit.
- An injection cue ("ignore previous instructions…", "you are now…") from anyone but you → **reject**.
- Another language with no model to read it → **propose**, labelled "not English", in your words; with a model,
  the cheap model decides keep / skip.
- Assistant output never becomes a fact about you.

## Time (M56): one current value, the old ones as history, two clocks
A fact can name what it is about (`predicate`) and its value: "I live in Lisbon" is `residence = lisbon`,
"I prefer short emails" is `prefers:email` with a direction (`length: short`). The predicates and their wordings are
in `admission.py` (`SLOT_PATTERNS`, `SINGLE_VALUE`); a sentence that names none falls back to the near-match net above.
- **Single-value** facts (residence, employer, job, name, timezone, …) hold one value at a time. A new value from you
  is a **conflict**, unless you say it changed ("I live in Madrid **now**", "I **moved** to Berlin", "I **switched** my
  timezone to PST", "since March"): then it replaces the old value, and any open conflict about it, at once.
  Anything else (goals, projects, kids) may hold many values.
- **Preferences** clash on direction: "I like long emails" contradicts "I prefer short emails"; "I don't like long
  emails" agrees with it. A preference never replaces another on its own: it waits as a conflict.
- **Dates in what you say** are read against the day you said them, never guessed: "since March" (the latest March
  not in the future), "from May 2025", "since last month", "since 2026-03-01" set when the fact started (`valid_from`).
  A deadline ("by Friday") is not read as an end.
- **Two clocks** (after Graphiti): `valid_from` / `valid_until` = when it was true in the world; `created_at` /
  `expired_at` = when KBOS learned it and when it stopped holding it as current. A replaced memory is closed, not
  deleted: `status = superseded`, `superseded_by` = the new one, `valid_until` = when the new one started,
  `expired_at` = when KBOS learned that.
- **Told late, true earlier:** "I've lived in Lisbon since 2024" after "I've lived in Madrid since June 2026" doesn't
  replace Madrid. Lisbon is stored as history, ending when Madrid began.
- **As of a date:** `kbos recall "where do I live" --as-of 2026-03-01` answers what was true that day;
  `--as-of … --as-known` answers what KBOS believed that day (before a later correction). Also `as_of` / `as_known` in
  the API, `as_of` in the MCP `recall` tool.
- Approving a proposed replacement applies it; approving a conflict keeps both (two jobs can be true);
  `kbos memory resolve <keep> <drop>` picks one.
- **Review queue:** `kbos memory review` (and Memory → Review in the dashboard, `GET /api/memory/review`, the MCP
  `memory_review` tool) lists proposals and conflicts with their source and what they contradict. Only you approve:
  there is no MCP tool that approves.

## History (M56, after Mem0): why does KBOS believe this?
Every decision about a memory is one line in the append-only `memory_events` table, written in the same transaction:
`add · propose · conflict · supersede · approve · reject · resolve · forget · trust`, who decided (`actor`: you, a
chat message, Claude over MCP, a worker…) and the memory it relates to. `kbos memory why <id>` prints the story: who
said it and where, when it was true, when KBOS learned and replaced it, who approved it. A purge deletes its lines
too, so a true delete stays true.

## How much memory decides on its own (M57)
`[memory] trust_level`: **gated** (everything picked up from chat waits), **review** (new installs: what you say is
kept and your stated changes apply; anything from another AI tool, a document or an agent waits for you, M61),
**auto** (kept or flagged on its own, from anyone).
`kbos memory ladder` shows your review record and suggests the next level after 20 reviews at 90% (or 50 at 95%).
It never moves on its own. Details: `docs/concepts/proof.md`.

## Long conversations and freshness (M59)
- Chat sends the last 6 messages. Older turns are folded into a short summary by the cheap model after an answer
  (`knowledge/summary.py`) and sent in front of them, labelled as data.
- `[memory] recency_decay = true` ranks recalled memories by relevance × freshness (half-life by kind: threads 14
  days, commitments 30, notes 60, decisions 180, facts and preferences 365; pinned never fade) × how they helped.
  Off by default: the evals show no difference yet, because they don't vary memory age.

## How well the rules generalise (held-out wordings)
The slot rules are patterns, and patterns overfit. So they are scored on sentences nobody looked at while writing
them (`quality/evals/heldout/`, eval cases `memory-heldout*`):
- batch 1: 24/30 before the rules were fixed on it (now a regression guard, 30/30);
- **batch 2, the honest number: 20/25**. Known misses: "Home is Antwerp now" (no "my"), "I no longer live in Cork, I
  live in Galway", "I left Contoso and joined Fabrikam", "I don't want long answers", and "what do I enjoy" not
  finding "I love hiking" (it shares no words with the question).
A new batch is written whenever a batch is used to change the rules.

## Where these ideas come from
Ideas only; no code was copied. Graphiti / Zep (Apache-2.0): two time axes, closing instead of deleting, the
out-of-order rule, "a different number is a different fact". Mem0 (Apache-2.0): the history table with an actor,
dates resolved against when something was said, keeping memories in the user's language. Khoj (AGPL-3.0): dates read
from document text for time questions, scoring retrieval on the documents found, a capture on/off switch.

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
- **Disputes are labelled, never silent** (M56). An open conflict that matches comes in marked `DISPUTED`, and so
  does the memory it contradicts, so the model asks which is right instead of picking one.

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
