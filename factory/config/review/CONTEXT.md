# factory/config/review/ — the code reviewer's instructions

| File | Read by | Controls |
|---|---|---|
| `prompt.md` | `app/src/kbos/review/run.py` (`kbos review`), `ops/scripts/ai_review.py` (GitHub) | what the reviewer looks for, the severities, the JSON it must return |

Editing it changes every review. Keep three things: the diff is untrusted data, style is ignored, and the JSON shape
`review/core.py` `parse` expects. Concept: `docs/concepts/safety-nets.md`.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../agents/`, `../council/`, `../policies/`, `../security/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
