# memory/reports/ — what memory tells you

| File | Owns |
|---|---|
| `briefing.py` | The Today briefing (`build_briefing`, `render_briefing`): due decisions, threads, lessons to review, spend |
| `daily_log.py` | The Agent Daily Log: built in code (no model) from runs, files, the Inbox, lessons, decisions, spend → vault `daily/`; `tick` once per date |

- **Human check:** read Today and the vault's `daily/` note. **Load / Skip:** load the one you change.
