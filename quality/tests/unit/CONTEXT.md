# quality/tests/unit/ — unit tests, one folder per subsystem

Find the test by group, then open that group's guide. Never list or read them all.

| Group | Holds | Files |
|---|---|---|
| `memory/` | what KBOS keeps, recalls and learns: admission, trust, time, claims, decisions, capsules, receipts, the session brief and observer | 27 |
| `knowledge/` | documents, search, answers, the wiki, vocabulary, graphs and context packing | 19 |
| `runtime/` | runs, workers, teams, the board, the council, tools, the judge, evals and voice | 39 |
| `connect/` | how AI tools and other systems plug in: MCP, connectors, harness setup, the plugin, the phone | 14 |
| `system/` | the base everything stands on: auth, storage, providers, privacy, security, install, update, doctor and the brain view | 30 |
| `repo/` | the repo keeping its own promises: structure, documented commands, the changelog, release versions | 4 |

Fixtures come from `../conftest.py`. Run one: `.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_memory.py`

## Work here (the contract)
- **Load:** this file, then the one group's guide.
- **Skip:** every other group; `../integration/` unless the change crosses subsystems.
- **Process:**
    1. Pick the group by the subsystem you change; a test for a new subsystem goes in the nearest group.
    2. Tests in one group may import helpers from another: `from tests.unit.<group>.test_x import …`.
    3. Run the group, then `.venv/Scripts/python -m pytest -q`.
- **Outputs:** a test file in one group, and its row in that group's guide.
- **Human check:** The owner sees the whole suite pass before anything is committed.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit`
