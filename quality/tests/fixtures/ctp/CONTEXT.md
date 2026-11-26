# quality/tests/fixtures/ctp/ — the Context Transfer Protocol schema, for checking KBOS's CTP export

## Purpose
`ctp-0.1.json` is the CTP v0.1 schema, copied unchanged from github.com/context-transfer-protocol/ctp-spec
(MIT License, Copyright (c) 2025 Context Transfer Protocol). `test_capsules.py` checks `kbos capsule show --ctp` against it.

## Invariants
- Never edited here: a newer CTP version is a new file next to it.

## Work here (the contract)
- **Load:** this file, then the one test file next to the code you change.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run the one file, then the whole suite (`.venv/Scripts/python -m pytest -q`) before finishing.
- **Outputs:** a test file beside its peers.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_capsules.py -k ctp`
