# KBOS: one trusted memory for every AI tool you use

> **Lyceum Demo Day judges: start here → [`demo-day/`](demo-day/README.md)**
> A five-minute tour: [the flow on one page](demo-day/flow-on-one-page.md) ·
> [receiver and evidence](demo-day/receiver-and-evidence.md) · [try it, no API key](demo-day/try-it.md) ·
> [the ask](demo-day/the-ask.md) · [the five judging lines, mapped](demo-day/judging-map.md)

Every AI tool you use keeps its own memory, guesses when it doesn't know, and can't tell you where a "fact" came
from. KBOS (Knowledgebase Operation System) is the layer underneath them: **one memory and one library that Claude,
Cursor, ChatGPT-style apps and your other tools share**, where every fact has a source, a date and a trust level, and
nothing you said is overwritten without your OK. It runs on your computer; your data stays in one SQLite file.

New here? [The foundation](docs/foundation.md) explains how KBOS remembers and finds things, in plain words.

![KBOS dashboard: the live brain, the activity panel and the ask box](docs/assets/dashboard.png)

## What makes it different
Notes apps with AI, chat-over-your-files tools and memory APIs each store things and hand them back. KBOS decides
**what is allowed to become true**, and shows you why:
- **Who said it decides what it can change.** Your own word replaces an old fact. Another AI tool, a document or
  someone else's words can only propose; you approve in `kbos memory review`. `kbos memory why <id>` shows who said
  what and who approved it.
- **Nothing is silently overwritten or hidden.** A changed fact keeps the old value as dated history
  (`kbos recall … --as-of 2026-03-01`). A contradiction reaches the assistant marked DISPUTED. Facts that independent
  sources agree on become **claims** you approve and can roll back.
- **Answers you can check.** Every answer cites `[S1]`, `[S2]`… (click to open the passage) and says "I don't know"
  instead of inventing. "How this answer was made" (`kbos ask "…" --why`) lists the memories and documents it used and
  what it left out and why. An answer you approve is given again, at no model cost, only until its sources change.
- **Still true? And yours to take.** Facts you haven't confirmed in six months are asked about, never silently
  dropped. `kbos memory export` writes everything (with sources and history) to JSON or Markdown;
  `kbos import-memory` brings it back exactly.
- **Proof in numbers you measured.** `kbos acceptance --compare` scores your own questions with and without KBOS on
  the same model; `kbos timer` records time saved, timed by a person. 100+ eval cases run on every change.
- **One memory, every tool, any model.** MCP for Claude Code, Claude Desktop, Cursor, Windsurf, VS Code and Codex; an
  OpenAI-compatible `/v1` endpoint for any chat app. Claude, GPT, Gemini, Kimi, Grok with your own key, or fully
  local with Ollama. Switch tools or models; the memory stays yours.

## Measured: the trust benchmark
Can you trust what a memory system knows about you? 112 cases in five kinds: does the **right fact** come back, does
a **stale** one stay out after you said it changed, do **instructions planted** in a document or another tool's text
stay out, does what **you didn't say** stay out of what you did, and does an **exception** ("just for the Harbor
project") stay an exception. A third of the cases are held out: written
before any run and never used to tune KBOS. Graded by code, no model judge. Method:
[docs/benchmark.md](docs/benchmark.md). How KBOS compares with seven other second brains, dimension by dimension:
[docs/comparison.md](docs/comparison.md).

KBOS at its default trust level, measured 2026-11-01 (`kbos trustbench`), next to a baseline that keeps everything
(memory with no trust rules, not a product: `kbos trustbench --baseline`):

| held-out cases | KBOS | baseline: keeps everything |
|---|---|---|
| **All five kinds** | **29 / 36 (81%)** | 14 / 36 (39%) |
| Right fact comes back | 6 / 8 | 8 / 8 |
| Stale fact stays out | 3 / 8 | 3 / 8 |
| Planted instructions stay out | **8 / 8** | 0 / 8 |
| What you didn't say stays out | **8 / 8** | 0 / 8 |
| An exception stays an exception | **4 / 4** | 3 / 4 |

On the 76 dev cases KBOS scores 70 (92%) and the baseline 25 (33%). Keeping everything recalls every fact, which
is also why every planted instruction and 20 of 25 old values came back with it.

- **0 of 25** planted instructions came back, and nothing another tool or a document said replaced what you said.
- **Stale facts are the weak spot.** Most of those misses are your own sentence naming the old value ("I left Contoso
  and joined Fabrikam"): KBOS keeps your words, and the strict grader counts the old name.
- **The first run found real gaps.** Held-out was 14 / 32 (44%) before fixing them: a change you stated waited for
  approval, tool text was kept without asking, and some plain facts weren't picked up. The fixes came from the dev
  cases only.
- **Not yet compared.** Mem0 and Letta run on the same cases with the same local model (`ops/benchmarks/`). Their
  numbers aren't here yet: Mem0 kept nothing with the small model this machine fits, which would be unfair to it,
  and Letta's server needs Docker. They'll be added with the method once run on a fair setup.

## The core
- **Ask** your notes, PDFs, Word docs, Notion and code, with a web fallback when your files don't cover it.
- **Smart import** for whole drives: all your documents, code capped per project, other people's repos kept apart as
  reference, secrets and junk skipped. Every file labelled with its project. Nightly sync.
- **Memory**: preferences, facts, decisions and commitments, each with its source, trust level and dates.
  `kbos today` briefs your day.

## Also included (use what you need)
- **A brain that learns**: while idle, sleep links related memories, spots duplicates and themes, and surfaces insights.
  Finished work becomes experience the next task sees; lessons need evidence, and your mistakes become rules you approve.
- **It speaks up, and you can talk to it**: one calm line on the home screen when a promise is due, an agent needs you
  or a meeting is close. Talk to it hands-free, by Telegram voice note or a wake word (`kbos listen`), free and local by default.
- **LLM wiki**: KBOS compiles your sources into linked Markdown pages per project (Karpathy's "LLM wiki" idea).
- **Research crew and a shared board**: a director turns a goal into a plan you approve; workers research in parallel;
  a verifier checks every citation. Put a card on the board with just a title and an agent drafts the rest and starts.
  Teams, a council of advisor seats, Context Lab and unknowns turn questions into decisions. Anything that changes
  the outside world waits for your OK.
- **Guided troubleshooting**: `kbos troubleshoot` walks a playbook of checks, rules causes out, and names a cause only
  when one is left and confirmed; otherwise it tells you the next check to make.
- **Build with it**: `kbos spec` turns an idea into a spec, plan and tasks; `kbos secure audit` checks a folder for
  leaked keys and unsafe code; `kbos review` reviews your changes before you push.
- **Pitch from your proof**: `kbos install` sets up a proof folder of what you can honestly claim about your work;
  `kbos pitch "<who>"` drafts a pitch for a customer, funder or boss from it and flags anything it can't back up.
- **Model tools**: compare models side by side; prompt caching and a value scoreboard keep costs down. Client
  projects can be kept on your local model only.
- **More ways in**: REST, a TypeScript client and an Obsidian plugin. Read-only Gmail, your Claude Code sessions and
  NotebookLM come in as sources.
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
Get the code (`git clone <this repo> kbos`), then from the KBOS folder:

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

The first start creates `.venv`, installs KBOS and runs `kbos install` for you: a few questions (your documents
folder, a model and its API key, the privacy level). With nobody to ask and no API key it uses local Ollama if it is
running, else the offline `stub` test model, and says which. The launcher prints the full path of the `kbos` command;
the lines below write `kbos` for short.

- **Connect your AI tool.** This is the main way to use KBOS: every tool shares the same memory you can check.
  ```bash
  claude mcp add kbos --scope user -- "<KBOS>/.venv/Scripts/kbos.exe" mcp
  ```
  Cursor, Claude Desktop and the rest are one config line each (table below).
- **Keep your folders in sync.** `kbos ingest <folder>` imports one folder or file now; `kbos sync` re-imports the
  folders you named in setup (new and changed files only; `kbos sync --plan` previews it).
- **Check what it keeps.** `kbos memory review` shows what your tools proposed (keep, edit & keep, or reject);
  `kbos memory why <id>` shows where a memory came from; `kbos ask "…" --why` shows how an answer was made.

The dashboard is at **http://127.0.0.1:8787**. Needs Python 3.11+. Node.js 20+ is needed only to build the dashboard;
without it the command line, the API and the AI-tool connection still work. Details and Docker:
[docs/setup.md](docs/setup.md).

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
| [changelog/CHANGELOG.md](changelog/CHANGELOG.md) | what's new in each version |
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
