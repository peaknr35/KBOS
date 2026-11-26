# memory/ — what KBOS keeps, recalls and learns, organised as a cognitive loop

## Purpose
Decide what is worth keeping, keep it with provenance, recall a small token-bounded packet for any LLM, and learn
from outcomes without turning guesses into facts. Rules and rationale: `docs/concepts/memory.md`.
Public API (unchanged): `from kbos.memory import Memory` (`__init__.py` re-exports it from `semantic/store.py`).

## The loop
```
online:      observe → retrieve → act → evaluate → record
background:  consolidate (sleep) → validate (claims, lessons) → back into retrieve
```
The stages and which function runs each: `factory/workflows/memory-loop/` (one contract per stage).

## Where things live (one folder per kind of memory; open only the one you need)
| Folder | Memory type | Holds |
|---|---|---|
| `working/` | working | what's in mind for the current task (the context manifest is built in `context/compiler.py`) |
| `episodic/` | episodic | what happened: `episodes.py` (append-only episodes, `for_task`, `record_run`, stats), `feedback.py` (👍 / 👎 / corrections on answers) |
| `semantic/` | semantic | what's known: `store.py` (`Memory`: remember, observe, correct, edit_and_approve, reject, confirm, forget, recall, skills), `origins.py` (a source in words plus a link to the original, M60), `claims.py`, `standing.py` (M66), `counterfactual.py` (M67: council options that lost, labelled), `decisions.py`, `importers.py` |
| `procedural/` | procedural | how to do things: `lessons.py` (saved lessons + objectives; proposals need supporting episodes + a test; `score_use`) |
| `metamemory/` | metamemory | decisions about memory: `admission.py` (what is worth keeping, trust, the injection gate), `ladder.py` (the trust ladder, M57: gated / review / auto, suggested from your review record), `attribution.py` (which layer failed), `confirm.py` ("Still true?", M60: facts unconfirmed for `confirm_after_days`), `health.py` (trust health counts, M60) |
| `export.py` | export | memory you own (M60): `to_json` / `write` (JSON file or Markdown folder with sources and history), `read_md`, `restore` (back exactly as it was; `kbos import-memory` detects both) |
| `retrieval/` | — | `recall.py`: the recall packet, ranking, linked memories, the relevance floor (abstains when nothing fits) |
| `loop/` | — | the background stages as code: `consolidate.py` (sleep: tags, synapses, decay, insights, claims), `reconsolidate.py` (links + helped/hurt from outcomes) |
| `reports/` | — | what memory tells you: `briefing.py` (Today, with the 6-step daily loop ticked from today's real activity), `daily_log.py` (the Agent Daily Log) |

`neuro/` keeps the four modulators. The M29 aliases at the old paths (`memory/<module>.py`, `neuro/sleep.py`) were
removed in M33: import from the folders above.

## Invariants
- Only `semantic/store.py` (`Memory`) writes `memories` / `memory_sources` / `memory_events`.
- Assistant output is never passed to `observe()`: only the user's words become user facts (chat calls it on every
  question; `[memory] observe = false` pauses it).
- Duplicates add a source, never confidence; a different number is never a duplicate. Implicit contradiction →
  `conflict` (both kept); only YOU supersede (explicit, a correction, or "it changed" on a single-value fact), with
  lineage. MCP (medium trust) → `propose`, a worker (low) → `conflict`.
- A superseded memory is closed, never deleted: `superseded_by`, `valid_until` (world time), `expired_at` (system
  time) (M56). Recall labels open conflicts `DISPUTED`; `recall(as_of=…, as_known=…)` answers either clock.
  Rules: `docs/concepts/memory.md` → Time, History.
- A current memory that names the value it replaced ("I left Contoso and joined Fabrikam") is stored as said, but
  a question about now is handed it with the replaced value masked (`[earlier value]`, `without_replaced` in
  `retrieval/recall.py`); a question about the past, or one that names the old value, gets it whole. The masked
  wording is in `packet.text` and on each item as `said`; `content` is always the stored sentence.
- Every decision is a `memory_events` line (who, what, when); a purge removes those lines too.
- `correct` passes the same checks as `remember` (secret, empty, injection from a non-owner source) and refuses a
  forgotten or rejected memory; `resolve_conflict` needs two different live memories, one of them in conflict (M74).
- Source `session` (saved sessions) always proposes, whatever the trust ladder (`admission.ALWAYS_PROPOSE`, M74).
- Someone else's words and standing instructions wait for you; an instruction to reveal a secret is never stored.
  Only a person approves (CLI `kbos memory`, dashboard, API): MCP can list the queue, never approve.
- Trust = who wrote it (`metamemory/admission.py`). Claims never edit memories; consolidation never edits content.
- `forget(purge=True)` removes a memory and everything derived from it (synapses, insights, claims, releases, events).
- Slot rules are measured on held-out wordings (`quality/evals/heldout/`): never tune on the batch that reports.

## Work here (the contract)
- **Load:** this file, then only the one subfolder you change (`semantic/store.py` for writes, `retrieval/recall.py` for recall, `metamemory/` for trust).
- **Skip:** `knowledge/`, `runtime/`, `app/web/`, `neuro/` unless the task names them.
- **Process:**
    1. Find the rule in `docs/concepts/memory.md` that the change touches.
    2. Write or change a test in `quality/tests/unit/test_memory*.py` first (it must fail).
    3. Change the one function; writes go only through `Memory` in `semantic/store.py`.
    4. Run Verify; for trust changes also run `test_correction_trust.py` and `test_mcp_writer.py`.
- **Outputs:** code in one subfolder plus its test; this file's tables if a file's job changed.
- **Human check:** The owner checks one thing: can any AI tool, script or import now replace a fact they set? If yes, it fails.
- **System role:** Holds the biggest stock (memories, sources, events). Loops: write → review queue → owner → judgments → trust ladder (only goes up today); feedback → links and lessons; sleep → insights. Every learning loop ends in a queue waiting for the owner.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_memory.py quality/tests/unit/memory/test_memory_trust.py quality/tests/unit/memory/test_memory_temporal.py quality/tests/unit/memory/test_memory_time_history.py`
`kbos eval run --provider stub --only memory`
