# quality/ — proof that KBOS works and keeps getting better

| Folder | Answers | Run |
|---|---|---|
| `tests/` | does the code do what it says? (no network, no keys) | `.venv/Scripts/python -m pytest -q` |
| `evals/` | is the *answer quality* better or worse after a change? (real model calls, cost tracked) | `kbos eval run` |

Change behavior → add or update a test next to its peers in the same commit. Change a prompt, model, persona or
retrieval setting → run the evals and compare on the Evals screen.
