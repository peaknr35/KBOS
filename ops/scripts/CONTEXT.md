# ops/scripts/ — maintenance and CI scripts

| Script | Does | Run |
|---|---|---|
| `demo_trust.py` | the 60-second trust demo: a clean made-up install that shows every trust feature, `--serve` runs it (shot list: `docs/demo-script.md`) | `.venv/Scripts/python ops/scripts/demo_trust.py --serve` |
| `build_release.py` | the PyPI package: bundles shipped files + the built dashboard into `kbos/_bundle`, builds, `twine check`, cleans up (no upload) | `<venv with build+twine>/python ops/scripts/build_release.py` |
| `fresh_install_check.py` | pre-sale gate 2 (M68): a clean install from the template imports the Harbor fixture and must answer question #1 completely, with a source; `--provider <name>` for a real model | `.venv/Scripts/python ops/scripts/fresh_install_check.py --provider ollama` |
| `smoke.py` | snapshot of CLI, API, MCP and web; `--compare` shows any difference (proves a refactor changed no behavior) | `.venv/Scripts/python ops/scripts/smoke.py --save before`, later `--compare before` |
| `bench_search.py` | times the three searches behind one answer on a real database (read-only) and checks results match the plain join | `.venv/Scripts/python ops/scripts/bench_search.py data/kbos.sqlite` |
| `check_icm.py` | every folder has a `CONTEXT.md`, entry files stay short, links and routes resolve | `.venv/Scripts/python ops/scripts/check_icm.py` (also a unit test + CI) |
| `scan_secrets.py` | fails when a tracked file holds a key-shaped string (tests skipped; mark a deliberate example `not-a-secret`) | `python ops/scripts/scan_secrets.py` (also CI) |
| `ai_review.py`, `sensitive_gate.py` | the GitHub `ai-review` check: the AI review that fails closed, and the sign-off for sensitive paths (rules in `app/src/kbos/review/core.py`) | GitHub only (`.github/workflows/ai-review.yml`) |
| `publish.py` | copies the tracked tree to a clean folder for GitHub, uses public versions of personal files from private `data/publish-overrides/` (stops if yours changed since), scans for personal data, commits (never pushes) | `.venv/Scripts/python ops/scripts/publish.py --to ../KBOS-public` |

Snapshots go to `data/smoke/` (private). Scripts read your token from `.env` and never print it.
