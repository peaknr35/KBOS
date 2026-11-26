# docs/business/ — selling KBOS work honestly

## Purpose
Documents for working with clients: what you hand over before setup, and the proof a buyer should ask for. People
read these; no code reads them.

## File map
| File | Owns |
|---|---|
| `client-data-disclosure.md` | what leaves the client's building, where it is processed, who sees it, their rights (sign before setup) |
| `consultant-trust-checklist.md` | the four buyer questions, the proof for each, what to have ready, what not to claim |

## Invariants
- Generic wording only: no real client names, no personal details. Your filled-in copies live outside the repo.
- Every claim matches what KBOS enforces today (`docs/concepts/safety-nets.md`).

## Read next only if needed
- `docs/concepts/safety-nets.md` — the code behind these promises
Skip: `app/`

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../assets/`, `../concepts/`, `../connect/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
