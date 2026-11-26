# quality/tests/unit/repo/ — tests for the repo keeping its own promises: structure, documented commands, the changelog, release versions

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_icm_structure.py` | the repo itself: every folder has a contract (`ops/scripts/check_icm.py`) |
| `test_changelog_folder.py` | (see the file's docstring) |
| `test_docs_commands.py` | (see the file's docstring) |
| `test_quick_start.py` | the install path as written down: one identical quick-start block in README, START-HERE and INSTALL_FOR_AGENTS; launchers (`START.bat`, `start.sh`); the Dockerfile dashboard path |
| `test_release_versions.py` | (see the file's docstring) |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/repo`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/repo`
