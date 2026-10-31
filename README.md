# KBOS: a second brain you run yourself

KBOS (Knowledgebase Operation System) turns your folders into a private assistant that **answers from your own
files with sources**, **remembers what matters about you**, **researches big questions with a small AI team**, and
**plugs into the AI tools you already use**. It runs on your computer; your data stays in one SQLite file.

![KBOS dashboard: the live brain, the activity panel and the ask box](docs/assets/dashboard.png)

- **Ask** your notes, PDFs, Word docs, Notion and code. Every answer cites `[S1]`, `[S2]`… (click to open the passage),
  falls back to the web when your files don't cover it, and says "I don't know" instead of inventing.
- **Smart import** for whole drives: all your documents, code capped per project, other people's repos kept apart as
  reference, secrets and junk skipped. Every file labelled with its project. Nightly sync.
- **Memory with provenance**: preferences, facts, decisions and commitments, each with its source and a trust level.
  Corrections keep history; independent sources become **claims** you approve and can roll back. `kbos today` briefs your day.
- **A brain that learns**: while idle, sleep links related memories, spots duplicates and themes, and surfaces insights.
  Finished work becomes experience the next task sees; lessons need evidence, and your mistakes become rules you approve.
- **It speaks up, and you can talk to it**: one calm line on the home screen when a promise is due, an agent needs you
  or a meeting is close. Talk to it hands-free, by Telegram voice note or a wake word (`kbos listen`), free and local by default.
- **LLM wiki**: KBOS compiles your sources into linked Markdown pages per project (Karpathy's "LLM wiki" idea).
- **Research crew and a shared board**: a director turns a goal into a plan you approve; workers research in parallel;
  a verifier checks every citation. Put a card on the board with just a title and an agent drafts the rest and starts.
  Teams, a council of advisor seats, Context Lab and unknowns turn questions into decisions. Anything that changes
  the outside world waits for your OK.
- **Build with it**: `kbos spec` turns an idea into a spec, plan and tasks; `kbos secure audit` checks a folder for
  leaked keys and unsafe code; `kbos review` reviews your changes before you push.
- **Pitch from your proof**: `kbos install` sets up a proof folder of what you can honestly claim about your work;
  `kbos pitch "<who>"` drafts a pitch for a customer, funder or boss from it and flags anything it can't back up.
- **Any model**: Claude, GPT, Gemini, Kimi, Grok with your own key, or fully local with Ollama. Compare them side by
  side; prompt caching and a value scoreboard keep costs down. Client projects can be kept on your local model only.
- **Connect anything**: MCP for Claude Code, Claude Desktop, Cursor, Windsurf, VS Code, Codex; an OpenAI-compatible
  `/v1` endpoint for any chat app; REST, a TypeScript client and an Obsidian plugin. Read-only Gmail, your Claude Code
  sessions and NotebookLM come in as sources.
- **On your phone**: Pocket, a phone view you open by scanning a QR code (`kbos remote qr`); capture notes or share
  links from any app; alerts by Telegram.

## What it looks like
Screenshots from a demo library of made-up notes (a bakery and a dental clinic).

| Ask: an answer with its sources | Knowledge: your projects, newest first |
|---|---|
| ![A cited answer: the five sources KBOS used, then the answer with citation 1](docs/assets/ask.png) | ![Knowledge screen: 9 documents in 3 projects, ranked by last change](docs/assets/knowledge.png) |
| **Memory: what it keeps, with trust** | **Today: insights and open threads** |
| ![Memory screen: notes and a preference, each with trust level, confidence and tags](docs/assets/memory.png) | ![Today screen: a new insight linking two memories, claims to review, calendar and open threads](docs/assets/today.png) |

## Quick start
```bash
git clone <this repo> kbos && cd kbos
```
Then double-click **`START.bat`** (Windows) or run **`./start.sh`** (macOS/Linux). It installs everything and opens
**http://127.0.0.1:8787**. Then:
```bash
kbos install                    # guided: API key (hidden), default model, folders to sync
kbos sync --plan && kbos sync   # preview, then import your folders
kbos doctor                     # check every part, with fixes
```
Needs Python 3.11+ and Node.js 20+ (for the dashboard). Details and Docker: [docs/setup.md](docs/setup.md).

## Connect your AI tools
| Tool | One step |
|---|---|
| Claude Code | `claude mcp add kbos --scope user -- "<KBOS>/.venv/Scripts/kbos.exe" mcp` |
| Claude Desktop, Cursor, Windsurf, VS Code, Codex, Gemini CLI | add the MCP server `kbos.exe mcp` to the tool's config |
| Any OpenAI-style app or SDK | base URL `http://127.0.0.1:8787/v1`, API key = your `KBOS_API_TOKEN` |
| Your phone | `kbos remote qr`, then scan it ([docs/connect/phone.md](docs/connect/phone.md)) |
| Gmail, Claude Code sessions | `kbos connect gmail`, `kbos connect claude-code` ([connectors](docs/connect/connectors.md)) |

Step-by-step pages: [docs/connect/](docs/connect/CONTEXT.md).

## Documentation
| Start with | |
|---|---|
| [docs/START-HERE.md](docs/START-HERE.md) | what KBOS is and the 5-minute path |
| [docs/concepts/](docs/concepts/CONTEXT.md) | knowledge, memory, trust and claims, the brain, the wiki, research, the board, voice, nudges, safety nets |
| [docs/operations/](docs/operations/CONTEXT.md) | sync, backups, troubleshooting, [updating](docs/operations/updating.md) (`kbos update --check`) |
| [CHANGELOG.md](CHANGELOG.md) | what's new in each version |
| [CLAUDE.md](CLAUDE.md) | the map for developers and coding agents |

## How the repo is organised
Every folder explains itself in a `CONTEXT.md` (the [ICM](https://arxiv.org/abs/2603.16021) method), so a person or
an AI agent can open any folder and know what it owns, what it reads and writes, and how to test it.

| Folder | Holds |
|---|---|
| `app/` | the product: Python backend (`src/kbos`), React dashboard (`web`), TS client + Obsidian plugin, plugins, sandbox |
| `factory/` | the rules every run reads: settings template, agent personas, policies, research workflow, schemas, templates, playbooks |
| `docs/` | setup, connect, concepts, operations, architecture, decisions |
| `quality/` | tests and evals |
| `ops/` | Docker / Cloud Run, maintenance scripts |
| `history/` | milestone specs: how KBOS was built, and its status |

Your data (`data/`, the wiki folder, `.env`, `settings.toml`) is gitignored and never leaves your machine unless you
choose a cloud model or Telegram backups.

## Privacy and modes
- **Personal** (default): everything is stored locally; remote access needs `KBOS_API_TOKEN`.
- **Public** (`KBOS_SERVER__MODE=public`): a shareable demo where users bring their own key and nothing is stored.
- **Privacy level** `local` | `hybrid` | `cloud`. Self-hosting the database doesn't make cloud model calls private;
  `local` plus Ollama does. Details: [docs/security.md](docs/security.md).

## Contributing and license
See [CONTRIBUTING.md](CONTRIBUTING.md). Tests: `.venv/Scripts/python -m pytest -q` (no keys, no network).
MIT licensed: see [LICENSE](LICENSE).
