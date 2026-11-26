# quality/ — proof that KBOS works and keeps getting better

| Folder | Answers | Run |
|---|---|---|
| `tests/` | does the code do what it says? (no network, no keys) | `.venv/Scripts/python -m pytest -q` |
| `evals/` | is the *answer quality* better or worse after a change? (real model calls, cost tracked) | `kbos eval run` |

Change behavior → add or update a test next to its peers in the same commit. Change a prompt, model, persona or
retrieval setting → run the evals and compare on the Evals screen.

## Work here (the contract)
- **Load:** this file, then the one test file next to the code you change. If the task is in a subfolder (`benchmarks/`, `evals/`, `tests/`), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../app/`, `../changelog/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run the one file, then the whole suite (`.venv/Scripts/python -m pytest -q`) before finishing.
- **Outputs:** a test file beside its peers.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
