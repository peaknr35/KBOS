# factory/config/security/ — rules for the security crew (M43)

| File | Owns |
|---|---|
| `launch-checklist.yaml` | the launch check (M65): 49 items in code / data / operations / business, each auto (signs in the code), ask (only you can say) or special (security/launch.py), with the fix prompt to give your AI |
| `rules.yaml` | static rules `kbos secure audit` checks: id, severity, languages, pattern (one-line regex), why, fix |

Add a rule by appending an entry; a reviewed exception is marked in code with `kbos: allow <rule-id>`.
Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_security.py`.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../agents/`, `../council/`, `../policies/`, `../review/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
