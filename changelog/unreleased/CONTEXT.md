# changelog/unreleased/ — changes not yet in a release

One file per change: `NNN-short-slug.md`, `NNN` one higher than the highest here (higher = newer = higher in
`CHANGELOG.md`). Each starts with `## Unreleased — <what changed for the user>`. After adding one, run
`python ops/scripts/build_changelog.py`. How to write an entry and how releasing works: `../CONTEXT.md`.

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
