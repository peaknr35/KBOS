# memory/semantic/ — what's known

| File | Owns |
|---|---|
| `store.py` | `Memory`, the only writer of `memories` / `memory_sources`: `remember`, `observe`, `correct`, `approve`, `resolve_conflict`, `forget`, `recall`, `today`, `save_skill` |
| `claims.py` | Claims (≥ 2 independent memories agree, at least one of them yours), approval gate, contradictions → insights, versioned releases + rollback, purge cascade |
| `decisions.py` | Decision records: conclusion, assumptions, flips_if, review date, outcome → a memory linked back |
| `unknowns.py` | Research that ends in a decision (M35): each unknown names the decision it affects (or waits under "later"), the evidence needed, the cheapest test and a time limit; at most 5 open; `answer()` → proceed / change / stop, settles the decision (`Decisions.settle`) and can add the next step to the board |
| `owner_model.py` | The owner model (M38): `reflect()` proposes lines with evidence (preferences, voice, standing decisions, what you check); only approved lines count; append-only log; approved preferences are recall's floor; exported to the vault |
| `importers.py` | Seed memory from a Claude memory export or a Perplexity export (`kbos import-memory`) |

- **Human check:** approve claims and memories on the Memory screen; nothing AI-only becomes a claim unreviewed.
- **Load / Skip:** load the one file you change; skip `loop/`, `reports/`.
