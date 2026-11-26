# docs/references/ — where the design came from

## Purpose
Background reading that explains *why* KBOS looks the way it does. Nothing here runs or is a source of truth;
the code and `docs/*.md` are. Read a file here only when you are questioning a design choice.

## What's here
| File | What it is |
|---|---|
| `kbos-original-design.md` | The first full design brief KBOS was built from (M0–M8) |
| `icm-agent-design-transcript.md` | The design conversation that applied ICM to agents (personas, contracts, memory) |
| `papers.md` | Research papers → what each changed in KBOS |
| `LINKS.md` | Vendor and spec docs we link to instead of copying |

## Rules
- Links, not copies: third-party docs and code are never committed. Local copies live in the gitignored
  `references-private/` (yours only, never published).
- Skip this folder for normal feature work.

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../assets/`, `../business/`, `../concepts/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
