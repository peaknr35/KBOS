# factory/config/security/ — rules for the security crew (M43)

| File | Owns |
|---|---|
| `rules.yaml` | static rules `kbos secure audit` checks: id, severity, languages, pattern (one-line regex), why, fix |

Add a rule by appending an entry; a reviewed exception is marked in code with `kbos: allow <rule-id>`.
Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_security.py`.
