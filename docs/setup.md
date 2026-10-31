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

**A new install starts with a short interview**, and KBOS sets itself up from your answers instead of defaults:
your business and what you do, the assistant's name and voice, the one folder of documents people look things up
in, the questions people ask over and over (with the right answer when you know it), how long finding an answer
takes today, whether the data must never leave this computer (then everything runs on a local model), a cloud model
and a daily spending cap if you want one, and topics to stay on. It reads what the computer can tell by itself
(memory, GPU, Ollama and its models) and suggests a local model that fits. Enter keeps the suggestion, `s` skips,
`b` goes back, Ctrl-C stops and the next `kbos install` continues. Before writing anything it shows every setting it
will change. Your answers are kept in `data/setup/answers.yaml`; your proof folder (`data/next-yes/`) starts with
your "before" number and your questions. At the end it imports the folder and runs your questions live, and the
score is saved as evidence.
- Setting up for someone else from your call notes: `kbos install --answers notes.yaml` (sample:
  `factory/templates/next-yes/answers.example.yaml`; add `-y` to skip the confirmation).
- Change your answers later: `kbos install --interview`, or one question: `kbos install --step questions`.
- Re-run the questions any time (do it at day 30): `kbos acceptance --save`.

An existing install skips the interview and asks only for missing keys and folders:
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
