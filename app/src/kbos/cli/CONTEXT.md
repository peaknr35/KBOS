# cli/ — the `kbos` command

## Purpose
Terminal access to the same services as the dashboard. Works without the API server running (reads the DB directly),
except that research runs need a `kbos worker` process to execute.

## File map
| File | Owns |
|---|---|
| `main.py` | the parser (`build_parser`: every `kbos` command, its arguments and `set_defaults(fn=…)`), `main()`, and `_svc`; re-exports every command from `commands/` (so `kbos.cli.main:main` and `from kbos.cli.main import cmd_…` work) |
| `commands/` | the command bodies, one module per area (setup, knowledge, memory, work, connect, admin): see `commands/CONTEXT.md` |
| `up.py` | `kbos up`: prepare missing setup, stop stale KBOS (`--restart`), run server with embedded worker, open browser (`START.bat`/`start.sh` call it); refreshes opted-in KBOS hooks (Claude Code, and `harness.refresh_hooks` for the other tools) |
| `install.py` | Guided first run: settings + .env, `KBOS_API_TOKEN`, keys (hidden input), default model, sync folders, DB, then the exact next commands (import, nightly sync, connect Claude/Cursor/OpenAI apps) |
| `update.py` | `kbos update`: compare VERSION with git / a folder / a .zip, back up (changed files, a patch of your edits, a git tag, a database copy) into `data/updates/<stamp>/`, apply without touching PRESERVE (`data/`, `.env*`, `settings.toml`…), reinstall + rebuild what changed, `kbos doctor`; `--check`, `--rollback` |
| `remote.py` | `kbos remote tailscale|status|off`: checks Tailscale (you install + sign in), `tailscale serve` → the phone door, saves `[remote]`; `save_remote` edits only that section of settings.toml |
| `doctor.py` | `kbos doctor`: read-only health check (Python/venv, settings, key names, default model, DB, schema + integrity, imports set aside, disk, dashboard, server + version skew, queued work with no worker, embeddings, MCP start time, nightly task), each with its fix. Opens the database read-only (`_read_db`), never migrates it; every check runs guarded (`_guarded`: an exception or a 45 s hang is its own row). `--json` prints one document (every check, level, fix) for agents (`INSTALL_FOR_AGENTS.md`), `--only <name>` runs matching checks; `_registrations` checks the KBOS command Claude Code / Claude Desktop actually start; `_harnesses` checks Cursor, Codex, Windsurf, Gemini CLI and VS Code (`connectors/harness.status`); `_claude_plugin` warns when the built plugin's `.mcp.json` runs a Python that's gone (rebuild it) |
| `architecture.py` | `kbos architecture` (M53): docs/architecture/map.md from imports between packages + why each exists (ADRs, milestone specs, `Why:` lines); `--check`; `check_icm.py` warns on parts with no reason |
| `bench.py` | `kbos bench` (M39): Python steps, cold/warm search, the database drive's random reads and kind, vector search, an optional model call; verdicts per part; kept in data/bench/ |

## Invariants
- Each command is a few lines calling a service. New logic goes in the service, not here.
- `install` never overwrites existing settings or non-empty keys.

## Work here (the contract)
- **Load:** this file, then the one module in `commands/` that holds the command (see `commands/CONTEXT.md`), and
  `main.py` only to find its `add_parser("<name>"` line.
- **Skip:** other commands; `api/`; `app/web/`.
- **Process:**
    1. Put new logic in the service module, not here.
    2. Add the parser and a few-line `cmd_` function that calls it.
    3. Run Verify and `python -m kbos <command> --help`.
- **Outputs:** a few lines in `main.py` (or `doctor.py` / `up.py`), plus a test.
- **Human check:** The owner runs the command once and reads the output: it should say what changed and what to do next, in plain words.
- **System role:** Holds no stock. `doctor.py` is the system's main sensor (90+ checks), but it's manual: nothing runs it on a schedule.

## Verify
`python -m kbos --help`; `pytest quality/tests/integration/test_cli.py`
