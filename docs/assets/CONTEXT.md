# docs/assets/ — screenshots for the README

## Purpose
Pictures of the dashboard, used by `README.md`. Taken from a demo KBOS filled with made-up notes (a bakery and a
dental clinic), never from a real library.

## File map
| File | Shows |
|---|---|
| `dashboard.png` | Home: the live brain, activity panel and the ask box |
| `ask.png` | A cited answer: the sources it used, then the answer with its citation |
| `knowledge.png` | Knowledge screen: documents, projects ranked by last change |
| `memory.png` | Memory screen: what KBOS keeps, each with type, trust and confidence |
| `today.png` | Today: insights, claims to review, calendar, open threads |

## Rules
- Only demo data. Never a screenshot of a real library, real memories or a real path.
- 1440×900, dark theme. Retake all of them together so they match.

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../business/`, `../concepts/`, `../connect/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
