# Install KBOS for someone (for AI agents)

You are an agent setting up KBOS on this person's computer. Each step has a command and a check that it worked; if a
check fails, use the recovery table at the end instead of retrying blindly. Ask the person before anything that
spends money, sends data off the machine, or changes their AI tools' settings.

## 1. Prerequisites
- Python 3.11 or newer: `python --version`.
- Node.js 20+ only to build the dashboard: `node --version` (optional; without it the command line, the API and
  the AI-tool connection still work).
- Optional local models: Ollama (`ollama --version`). Ask before pulling a model: they are gigabytes.

## 2. Install
The whole path, from the KBOS folder (the same block as `README.md` and `docs/START-HERE.md`):

<!-- quick-start -->
```bash
./start.sh                                    # Windows: START.bat. The first run sets KBOS up, then starts it; leave it running
.venv/bin/kbos ingest "<your notes folder>"   # in a second terminal. Windows: .venv\Scripts\kbos (kbos is not on PATH)
.venv/bin/kbos ask "what do my notes say about <topic>?"
.venv/bin/kbos doctor                         # checks every part and prints the fix for anything wrong
```
<!-- /quick-start -->

The first time the dashboard says it needs your API token, open its Settings screen and paste the value of
`KBOS_API_TOKEN` from `.env` (setup created it; the launcher prints this reminder too).

What you need to know as an agent:
- **The launcher never returns**: it runs the server in the foreground. Start it as a background process, or let
  the person start it, and run the other commands separately.
- **`kbos` is not on PATH.** Use `.venv/bin/kbos` (Windows: `.venv\Scripts\kbos.exe`); the launcher prints the full
  path. Every `kbos …` below means that file.
- **The first start runs `kbos install` before the server.** With a person at the keyboard it asks a few questions
  (documents folder, model, key, privacy level). Started by you with no keyboard, it takes the defaults instead,
  the same as `kbos install --yes`.
- **`kbos install --yes` with no API key** sets the default model to local Ollama when Ollama is running with a chat
  model, otherwise to the offline `stub`, and prints which. Nothing leaves the machine either way. The `stub` is a
  test model: it proves the install works, it does not write real answers. A person who has a key keeps their model.
- `kbos install --answers answers.yaml` sets up from a YAML file of the person's answers (sample:
  `factory/templates/next-yes/answers.example.yaml`; add `--yes` to skip the confirmation).
- To install without starting the server: `python -m venv .venv`, then `.venv/bin/python -m pip install -e .`
  (Windows: `.venv\Scripts\python`), then `kbos install --yes`.

Ask the person for an API key only if they want a cloud model; it goes in `.env`, never in chat logs or memory.

**Check:** `kbos doctor --quick --json` prints `"ok": true` (warnings are fine; a `fail` row has a `fix`).

## 3. Connect their AI tool
Claude Code (ask first: it changes their Claude settings):
`claude mcp add kbos --scope user -- "<KBOS folder>/.venv/Scripts/kbos.exe" mcp`
(macOS/Linux: `"<KBOS folder>/.venv/bin/kbos" mcp`). Other tools: `docs/connect/`.

**Check:** `kbos doctor --json --only registration` shows each registration as `ok`, and `claude mcp list` shows
`kbos ✓ connected`.

## 4. Import their material and start
- `kbos ingest "<folder>"` imports notes, PDFs, Word files, code. Files that hang or crash the reader are set aside
  and listed by `kbos doctor`; the rest still import. (`kbos sync` re-imports the folders named in setup.)
- `kbos up` starts the dashboard and the background worker at http://127.0.0.1:8787 (the launcher runs
  `kbos up --restart`); it stays in the foreground.

**Check:** `kbos ask "what is in my notes about <topic>?"` answers with `[S1]`-style sources.

## Recovery by doctor check
Run `kbos doctor --json`, then for each row whose `level` is `fail` or `warn`:

| Check name | What it means | Do this |
|---|---|---|
| `settings` | `settings.toml` doesn't parse or a value is invalid | Show the person the `detail` (it names the line); fix that line |
| `default model` | the model needs a key that isn't in `.env` | Ask for the key, or switch to `stub` / local Ollama |
| `schema` (not applied yet) | new code, database not migrated yet | `kbos up --restart` (a copy is kept in `data/backups/` first) |
| `schema` (newer than this code) | the database came from a newer KBOS | `kbos update` to that version; don't downgrade further |
| `migration` | a migration failed and was rolled back | Read `detail`, fix the cause (disk full, file locked), then `kbos up --restart` |
| `integrity` | SQLite reports damage | Stop KBOS; with the person's OK, copy the newest `data/backups/pre-migrate-*.sqlite` or `data/updates/<stamp>/kbos.sqlite` over `data/kbos.sqlite` (keep the damaged file), then `kbos up` |
| `server version` | the running server is older than the installed code | `kbos up --restart` |
| `queued work` | research runs are waiting with no worker | `kbos up` |
| `* registration` | the tool starts a KBOS command that no longer exists | Register it again with the command in `fix` (ask first) |
| `imports set aside` | some files hang or crash the reader | Tell the person which file; re-save or move it; it's retried when it changes |
| `MCP bridge` | `kbos mcp` doesn't answer | `docs/operations/troubleshooting.md#mcp` |

`kbos doctor` exits 0 when nothing failed and 1 when something did; it never changes the database.
