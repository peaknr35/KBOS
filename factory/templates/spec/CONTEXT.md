# factory/templates/spec/ — the starting point for `kbos spec`

| File | Owns |
|---|---|
| `constitution.md` | the default project rules stage 1 of `kbos spec` starts from (runtime/spec.py); a spec's own copy lives in `data/specs/<id>/` |

Edit this file to change the rules for every new spec. Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_spec.py`.

## Work here (the contract)
- **Load:** this file, then the one template you will copy.
- **Skip:** `../blueprint/`, `../next-yes/`, `../troubleshooting/`, `../vault/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
