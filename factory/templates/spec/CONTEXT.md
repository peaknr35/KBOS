# factory/templates/spec/ — the starting point for `kbos spec`

| File | Owns |
|---|---|
| `constitution.md` | the default project rules stage 1 of `kbos spec` starts from (runtime/spec.py); a spec's own copy lives in `data/specs/<id>/` |

Edit this file to change the rules for every new spec. Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_spec.py`.
