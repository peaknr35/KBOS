# neuro/ — the brain that learns

## Purpose
The learning layer on top of memory (concept from Nati OS, reimplemented for KBOS): while you're idle, **sleep**
replays memories and builds structure; **neuromodulators** are four honest gauges of how KBOS is doing.

## File map
| File | Owns |
|---|---|
| `sleep.py` | `consolidate()` as a `Job` "Sleep": auto-tag (tags only), synapses (shared concepts; semantic when embeddings exist), near-duplicate / link / theme / stale-thread insights, board (review cards for due decisions, stuck-card insights), optional cheap-model synthesis (cited ids, evidence-wrapped), then `memory.build_claims()` + release. `sleep_loop()` runs it from the server when idle (settings `[sleep]`) |
| `modulators.py` | DA (wins vs setbacks 2 h), ACh (focus on one run 10 min), NE (running + waiting + errors), 5HT (calm) — each with a `why` line, from real tables only |

Synapses (`associations`) are also used by `memory/recall.py`: strongly linked memories come along with results
(associative recall) and memories recalled together strengthen their link (`strengthen`, Hebbian).

## Invariants
- Sleep never edits or deletes a memory's content; duplicates become suggestions.
- Sleep never fights another job: the loop skips when `jobs.busy()`; `POST /api/brain/sleep` returns 409.
- Modulators move only because a number moved — no decorative animation (same rule as app/web/src/brain).

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/test_neuro.py`

Skip: `app/web/`, `runtime/`.
