# .github/ — GitHub automation

| Path | Does |
|---|---|
| `workflows/ci.yml` | on every push and pull request: pytest (no keys, no network), `ops/scripts/check_icm.py`, and the dashboard build |

Run the same checks locally before pushing: `.venv/Scripts/python -m pytest -q`, `python ops/scripts/check_icm.py`,
`cd app/web && npm run build`.
