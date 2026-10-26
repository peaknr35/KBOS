# cli/ — the `kbos` command

## Purpose
Terminal access to the same services as the dashboard. Works without the API server running (reads the DB directly),
except that research runs need a `kbos worker` process to execute.

## File map
| File | Owns |
|---|---|
| `main.py` | argparse commands: install, serve, worker, ingest, ask, brainstorm, dispatch, monitor, remember, recall, forget, correct, today, runs, answer, cancel, retry, eval, store (Telegram storage), google-auth |
| `up.py` | `kbos up`: prepare missing setup, stop stale KBOS (`--restart`), run server with embedded worker, open browser (`START.bat`/`start.sh` call it) |
| `install.py` | Guided first run: settings + .env, `KBOS_API_TOKEN`, keys (hidden input), default model, sync folders, DB, then the exact next commands (import, nightly sync, connect Claude/Cursor/OpenAI apps) |
| `doctor.py` | `kbos doctor`: read-only health check (Python/venv, settings, key names, default model, DB, disk, dashboard, server, embeddings, MCP start time, nightly task), each with its fix |

## Invariants
- Each command is a few lines calling a service. New logic goes in the service, not here.
- `install` never overwrites existing settings or non-empty keys.

## Verify
`python -m kbos --help`; `pytest quality/tests/integration/test_cli.py`
