# ops/scripts/ — maintenance and CI scripts

| Script | Does | Run |
|---|---|---|
| `smoke.py` | snapshot of CLI, API, MCP and web; `--compare` shows any difference (proves a refactor changed no behavior) | `.venv/Scripts/python ops/scripts/smoke.py --save before`, later `--compare before` |
| `bench_search.py` | times the three searches behind one answer on a real database (read-only) and checks results match the plain join | `.venv/Scripts/python ops/scripts/bench_search.py data/kbos.sqlite` |
| `check_icm.py` | every folder has a `CONTEXT.md`, entry files stay short, links and routes resolve | `.venv/Scripts/python ops/scripts/check_icm.py` (also a unit test + CI) |
| `publish.py` | copies the tracked tree to a clean folder for GitHub, uses public versions of personal files from private `data/publish-overrides/` (stops if yours changed since), scans for personal data, commits (never pushes) | `.venv/Scripts/python ops/scripts/publish.py --to ../KBOS-public` |

Snapshots go to `data/smoke/` (private). Scripts read your token from `.env` and never print it.
