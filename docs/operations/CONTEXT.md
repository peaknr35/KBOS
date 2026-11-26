# docs/operations/ — keeping KBOS running

| Page | For |
|---|---|
| [release.md](release.md) | building the PyPI package and checking it in a fresh venv (no upload: publishing is your step) |
| [sync.md](sync.md) | keeping folders imported: `kbos sync`, the nightly task, smart import, background jobs |
| [performance.md](performance.md) | where KBOS spends its time (`kbos bench`), why it's Python, real token counts, the compiler gate for agent code | `cli/bench.py`, `tokens.py`, `runtime/codecheck.py` |
| [updating.md](updating.md) | moving to a newer KBOS: `kbos update --check`, `kbos update`, `--rollback`; what's never touched; What's new |
| [commands.md](commands.md) | the command manual: every `kbos` command and its options, generated from the CLI (`ops/scripts/build_commands.py`), never edited by hand |
| [backups.md](backups.md) | what to back up, the restore runbook (tested with `kbos backup restore-test`), RPO / RTO, moving to a new computer |
| [security-audit-2026-11.md](security-audit-2026-11.md) | the seven-doors audit (keys, data access, IDs, admin, spend, webhooks) plus support, access, model routing and recovery: findings, evidence, fixes, what's proposed after the freeze |
| [telegram-storage.md](telegram-storage.md) | optional encrypted off-machine storage and nightly DB snapshots in a private Telegram channel |
| [troubleshooting.md](troubleshooting.md) | symptoms → fixes (start here when something's off, after `kbos doctor`) |
| [production-readiness.md](production-readiness.md) | the company-AI and system-design audit: what KBOS has, what it added, and the trigger for every next step |

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../assets/`, `../business/`, `../concepts/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
