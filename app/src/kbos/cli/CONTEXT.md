# cli/ — the `kbos` command

## Purpose
Terminal access to the same services as the dashboard. Works without the API server running (reads the DB directly),
except that research runs need a `kbos worker` process to execute.

## File map
| File | Owns |
|---|---|
| `main.py` | argparse commands: install, serve, worker, ingest, ask, brainstorm, spec (M42), dispatch, monitor, secure (M43), debt, design (M44), graph impact|symbol (M45), council --ship, remember, recall, forget, correct, today, runs, answer, cancel, retry, eval, store (Telegram storage), google-auth |
| `up.py` | `kbos up`: prepare missing setup, stop stale KBOS (`--restart`), run server with embedded worker, open browser (`START.bat`/`start.sh` call it) |
| `install.py` | Guided first run: settings + .env, `KBOS_API_TOKEN`, keys (hidden input), default model, sync folders, DB, then the exact next commands (import, nightly sync, connect Claude/Cursor/OpenAI apps) |
| `update.py` | `kbos update`: compare VERSION with git / a folder / a .zip, back up (changed files, a patch of your edits, a git tag, a database copy) into `data/updates/<stamp>/`, apply without touching PRESERVE (`data/`, `.env*`, `settings.toml`…), reinstall + rebuild what changed, `kbos doctor`; `--check`, `--rollback` |
| `remote.py` | `kbos remote tailscale|status|off`: checks Tailscale (you install + sign in), `tailscale serve` → the phone door, saves `[remote]`; `save_remote` edits only that section of settings.toml |
| `doctor.py` | `kbos doctor`: read-only health check (Python/venv, settings, key names, default model, DB, schema + integrity, imports set aside, disk, dashboard, server + version skew, queued work with no worker, embeddings, MCP start time, nightly task), each with its fix. Opens the database read-only (`_read_db`), never migrates it; every check runs guarded (`_guarded`: an exception or a 45 s hang is its own row) |
| `architecture.py` | `kbos architecture` (M53): docs/architecture/map.md from imports between packages + why each exists (ADRs, milestone specs, `Why:` lines); `--check`; `check_icm.py` warns on parts with no reason |
| `bench.py` | `kbos bench` (M39): Python steps, cold/warm search, the database drive's random reads and kind, vector search, an optional model call; verdicts per part; kept in data/bench/ |

## Invariants
- Each command is a few lines calling a service. New logic goes in the service, not here.
- `install` never overwrites existing settings or non-empty keys.

## Verify
`python -m kbos --help`; `pytest quality/tests/integration/test_cli.py`
