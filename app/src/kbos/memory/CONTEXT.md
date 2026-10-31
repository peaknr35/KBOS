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
| `semantic/` | semantic | what's known: `store.py` (`Memory`: remember, observe, correct, forget, recall, skills), `claims.py`, `decisions.py`, `importers.py` |
| `procedural/` | procedural | how to do things: `lessons.py` (saved lessons + objectives; proposals need supporting episodes + a test; `score_use`) |
| `metamemory/` | metamemory | decisions about memory: `admission.py` (what is worth keeping, trust, the injection gate), `attribution.py` (which layer failed) |
| `retrieval/` | — | `recall.py`: the recall packet, ranking, linked memories, the relevance floor (abstains when nothing fits) |
| `loop/` | — | the background stages as code: `consolidate.py` (sleep: tags, synapses, decay, insights, claims), `reconsolidate.py` (links + helped/hurt from outcomes) |
| `reports/` | — | what memory tells you: `briefing.py` (Today, with the 6-step daily loop ticked from today's real activity), `daily_log.py` (the Agent Daily Log) |

`neuro/` keeps the four modulators. The M29 aliases at the old paths (`memory/<module>.py`, `neuro/sleep.py`) were
removed in M33: import from the folders above.

## Invariants
- Only `semantic/store.py` (`Memory`) writes `memories` / `memory_sources`.
- Assistant output is never passed to `observe()`: only the user's words become user facts.
- Duplicates add a source, never confidence. Implicit contradiction → `conflict` (both kept); only an explicit
  statement or correction supersedes, with lineage.
- Trust = who wrote it (`metamemory/admission.py`). Claims never edit memories; consolidation never edits content.
- `forget(purge=True)` removes a memory and everything derived from it (synapses, insights, claims, releases).

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_memory.py quality/tests/unit/test_memory_trust.py`
