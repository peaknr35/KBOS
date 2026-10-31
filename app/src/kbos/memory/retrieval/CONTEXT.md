# memory/retrieval/ — recall

One job: `recall.py` builds the recall packet for a request: pinned + the newest preferences + keyword / semantic
matches + synapse-linked memories, within the token budget and the request's scope (`global` + its scope only).
Links between memories change only after an outcome is known (`loop/reconsolidate.py`): co-retrieval alone teaches nothing.

- **Human check:** the Ask "why" panel and a run's manifest list the recalled memory ids.
- **Load / Skip:** load when changing what an answer remembers; skip `loop/`.
