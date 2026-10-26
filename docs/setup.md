# Setup

## What you need
- **Python 3.11+** ([python.org](https://www.python.org/downloads/); on Windows tick "Add to PATH").
- **Node.js 20+** for the dashboard ([nodejs.org](https://nodejs.org)). Without it, the CLI and API still work.
- One **API key** (Anthropic, OpenAI, Gemini, Kimi or xAI), or [Ollama](https://ollama.com) for fully local models.
- Optional: **Docker**, if you prefer containers (adds private web search and the code sandbox).

## One click
| OS | Do | What happens |
|---|---|---|
| Windows | double-click `START.bat` | creates `.venv`, installs KBOS, creates settings + `.env`, builds the dashboard, starts server + worker, opens the browser |
| macOS / Linux | `./start.sh` | the same |

Run it again after every update. The terminal command is `kbos up --restart`.

## Guided setup: `kbos install`
Safe to re-run; it never overwrites a key or setting you already have.
1. **API keys**: paste the ones you have (input is hidden). They go to `.env`, which git never sees.
2. **Default model**: if your default provider has no key, it offers one that does.
3. **Folders**: your Obsidian vault and the folders to keep in sync (separate several with `;`).
4. **Database**: created in `data/kbos.sqlite`.
5. **Next steps**: the exact commands to import, schedule the nightly sync, and connect Claude, Cursor or an
   OpenAI-style app, with the paths on your machine filled in.

Then preview the import and run it:
```bash
kbos sync --plan     # what would be imported and what's skipped (and why); writes nothing
kbos sync            # import; later runs only pick up new or changed files
```
Smart import keeps all your documents, caps code per project (best files first), skips dependencies, build output
and anything that looks like a secret, and files other people's repos as reference material
([concepts/knowledge.md](concepts/knowledge.md)).

## Where settings live
| What | File |
|---|---|
| API keys and tokens | `.env` (gitignored; template `.env.example`) |
| Models, default provider, privacy level, budgets, sync folders | `factory/config/settings.toml` (gitignored; template `settings.example.toml`) |
| Agent personas, tool approval rules | `factory/config/agents/`, `factory/config/policies/` |

An environment variable `KBOS_<SECTION>__<KEY>` overrides any setting (e.g. `KBOS_SERVER__PORT=9000`).

## Check it
```bash
kbos doctor          # every part, with a fix for anything wrong (prints key names, never values)
```

## Docker instead
```bash
cp .env.example .env            # add your keys
docker compose up --build -d    # api + worker + SearXNG web search + code sandbox
```
Fully local models: `docker compose --profile local up -d`, then `docker compose exec ollama ollama pull llama3.2`.

## Manual (no scripts)
```bash
python -m venv .venv
.venv/Scripts/activate                 # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cd app/web && npm install && npm run build && cd ../..
kbos install
kbos up
```
