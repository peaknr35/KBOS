# memory/reports/ — what memory tells you

| File | Owns |
|---|---|
| `briefing.py` | The Today briefing (`build_briefing`, `render_briefing`): due decisions, threads, lessons to review, spend |
| `owner_summary.py` | the owner summary (M73): rewritten once a day in code from the last 7 days; stale lines retired to the day's log, a snapshot first, a hand edit held, never written over; `fade_counters` (run by hand until M72's baseline) |
| `daily_log.py` | The Agent Daily Log: built in code (no model) from runs, files, the Inbox, lessons, decisions, spend → vault `daily/`; `tick` once per date |

- **Human check:** read Today and the vault's `daily/` note. **Load / Skip:** load the one you change.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../episodic/`, `../loop/`, `../metamemory/`, `../procedural/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
