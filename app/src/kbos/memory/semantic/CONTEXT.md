# memory/semantic/ — what's known

| File | Owns |
|---|---|
| `store.py` | `Memory`, the only writer of `memories` / `memory_sources`: `remember`, `observe`, `correct`, `approve`, `edit_and_approve`, `reject`, `confirm`, `resolve_conflict`, `forget`, `recall`, `today`, `save_skill`. M68: a secret-revealing instruction is `_quarantine`d (status `quarantined`: in `review_queue()` with `quarantined: true`, never recalled, `approve()` raises); a stated change (`update`) or a clean preference flip (same value, other `polarity`) closes the old fact; an unexplained new value stays a conflict |
| `origins.py` | Where a memory came from, in words, with a link to the original message, memory, card or run (M60); used by `why`, the review queue, MCP `recall` and answer provenance |
| `claims.py` | Claims (≥ 2 independent memories agree, at least one of them yours), approval gate, contradictions → insights, versioned releases + rollback, purge cascade; scoped and one-off exceptions are kept beside a claim (`claims.exceptions`, M66), never counted against it |
| `standing.py` | Standing questions per project (M66): `add`, `propose_refresh`, `approve`, `check` (sleep proposes when sources change), `approved` (read by MCP and the session brief); purge clears any answer a memory backed |
| `counterfactual.py` | Council options that lost, as labelled notes (M67): six sections, first line `SYNTHETIC COUNTERFACTUAL // this option was never shipped`, written through `Memory.add_counterfactual` (`kind=note`, `subject=counterfactual`, low trust, source the council artifact); never a rival or echo, never in claims, the session brief or nudges; recall shows `[note, COUNTERFACTUAL]` |
| `decisions.py` | Decision records: conclusion, assumptions, flips_if, review date, outcome → a memory linked back |
| `unknowns.py` | Research that ends in a decision (M35): each unknown names the decision it affects (or waits under "later"), the evidence needed, the cheapest test and a time limit; at most 5 open; `answer()` → proceed / change / stop, settles the decision (`Decisions.settle`) and can add the next step to the board |
| `owner_model.py` | The owner model (M38): `reflect()` proposes lines with evidence (preferences, voice, standing decisions, what you check); only approved lines count; append-only log; approved preferences are recall's floor; exported to the vault |
| `importers.py` | Seed memory from a Claude memory export or a Perplexity export, or restore a KBOS export exactly (`kbos import-memory`) |

- **Human check:** approve claims and memories on the Memory screen; nothing AI-only becomes a claim unreviewed.
- **Load / Skip:** load the one file you change; skip `loop/`, `reports/`.
