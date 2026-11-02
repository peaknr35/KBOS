# docs/operations/ — keeping KBOS running

| Page | For |
|---|---|
| [release.md](release.md) | building the PyPI package and checking it in a fresh venv (no upload: publishing is your step) |
| [sync.md](sync.md) | keeping folders imported: `kbos sync`, the nightly task, smart import, background jobs |
| [performance.md](performance.md) | where KBOS spends its time (`kbos bench`), why it's Python, real token counts, the compiler gate for agent code | `cli/bench.py`, `tokens.py`, `runtime/codecheck.py` |
| [updating.md](updating.md) | moving to a newer KBOS: `kbos update --check`, `kbos update`, `--rollback`; what's never touched; What's new |
| [backups.md](backups.md) | what to back up, how to restore, moving to a new computer |
| [telegram-storage.md](telegram-storage.md) | optional encrypted off-machine storage and nightly DB snapshots in a private Telegram channel |
| [troubleshooting.md](troubleshooting.md) | symptoms → fixes (start here when something's off, after `kbos doctor`) |
| [production-readiness.md](production-readiness.md) | the company-AI and system-design audit: what KBOS has, what it added, and the trigger for every next step |
