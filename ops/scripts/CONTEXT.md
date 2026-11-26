# ops/scripts/ — maintenance and CI scripts

| Script | Does | Run |
|---|---|---|
| `demo_trust.py` | the 60-second trust demo: a clean made-up install that shows every trust feature, `--serve` runs it (shot list: `docs/demo-script.md`) | `.venv/Scripts/python ops/scripts/demo_trust.py --serve` |
| `build_release.py` | the PyPI package: bundles shipped files + the built dashboard into `kbos/_bundle`, builds, `twine check`, cleans up (no upload) | `<venv with build+twine>/python ops/scripts/build_release.py` |
| `build_commands.py` | builds `docs/operations/commands.md` from `build_parser()`; `--check` fails when it drifts (a unit test runs it) | `.venv/Scripts/python ops/scripts/build_commands.py [--check]` |
| `build_changelog.py` | builds `CHANGELOG.md` from `changelog/` (header, unreleased newest first, releases newest first, earlier); `--check` fails when they differ (a unit test runs it) | `.venv/Scripts/python ops/scripts/build_changelog.py [--check]` |
| `build_claude_plugin.py` | the KBOS Claude Code plugin for this install (kb-* skills, `factory/kits/` tools, MCP, hooks) into `~/.kbos/claude-plugin` | `.venv/Scripts/python ops/scripts/build_claude_plugin.py`, then `/plugin marketplace add` the printed folder |
| `smoke.py` | snapshot of CLI, API, MCP and web; `--compare` shows any difference (proves a refactor changed no behavior) | `.venv/Scripts/python ops/scripts/smoke.py --save before`, later `--compare before` |
| `bench_search.py` | times the three searches behind one answer on a real database (read-only) and checks results match the plain join | `.venv/Scripts/python ops/scripts/bench_search.py data/kbos.sqlite` |
| `check_icm.py` | every folder has a `CONTEXT.md`, entry files stay short, links and routes resolve | `.venv/Scripts/python ops/scripts/check_icm.py` (also a unit test + CI) |
| `scan_secrets.py` | fails when a tracked file holds a key-shaped string (tests skipped; mark a deliberate example `not-a-secret`) | `python ops/scripts/scan_secrets.py` (also CI) |
| `ai_review.py`, `sensitive_gate.py` | the GitHub `ai-review` check: the AI review that fails closed, and the sign-off for sensitive paths (rules in `app/src/kbos/review/core.py`) | GitHub only (`.github/workflows/ai-review.yml`) |
| `publish.py` | copies the tracked tree to a clean folder for GitHub, uses public versions of personal files from private `data/publish-overrides/` (stops if yours changed since), scans for personal data, commits (never pushes) | `.venv/Scripts/python ops/scripts/publish.py --to ../KBOS-public` |

Snapshots go to `data/smoke/` (private). Scripts read your token from `.env` and never print it.

## Work here (the contract)
- **Load:** this file, then the one script or config the task names.
- **Skip:** `../benchmarks/`, `../deploy/`; anything this guide doesn't name.
- **Process:**
    1. Scripts are read-only checks or builds unless this guide says otherwise; say what a script writes.
    2. Never push, publish or deploy from a script without the owner asking.
    3. Run the script once on this repo and read its output.
- **Outputs:** one script or config, and its row in this guide.
- **Human check:** The owner runs the command in this guide and reads what it reports.
