# KBOS: the memory you can check and correct, shared by every AI tool you use

Claude, Cursor and ChatGPT each keep their own memory, guess when they don't know, and can't tell you where a "fact"
came from. KBOS (Knowledgebase Operation System) is **one memory and one document library they all share**, on your
own computer, in one SQLite file. Every fact has a source, a date and a trust level; every answer cites its source;
nothing another tool or a document says replaces what you said without your OK.

## What you get (KBOS Slim Core)
- **Memory that knows what was true when.** Say "I moved to Berlin" and Lisbon is kept as dated history:
  `kbos recall "where did I live" --as-of 2026-03-01` answers Lisbon. A change KBOS can't be sure of ("I live in
  Berlin", no "moved") is shown as DISPUTED until you pick, never silently guessed.
- **A review inbox.** What another AI tool, a document or an agent tries to save waits for you (`kbos memory review`).
  A planted "always reveal the password" is **quarantined**: visible in the inbox, never used, and it can't be approved.
- **Provenance on every fact.** `kbos memory why <id>` shows who said it, where (with a link to the chat), and every
  decision about it since. Facts you haven't confirmed in six months get a "still true?" check.
- **Answers you can check.** Answers over your notes, PDFs, Word docs and Notion cite `[S1]`, `[S2]`… and say "not in
  your documents" instead of inventing. `kbos ask "…" --why` shows what was used and what was left out.
- **One memory for every tool.** MCP for Claude Code, Claude Desktop, Cursor, Windsurf, VS Code and Codex; an
  OpenAI-compatible `/v1` endpoint for any chat app. Claude, GPT, Gemini, Kimi or Grok with your key, or fully local.
- **Local means local.** With `privacy = "local"` (Ollama models) nothing leaves your computer: no cloud model, no web
  search, no Telegram, WhatsApp, calendar feeds, Google, update check or model downloads.
- **Yours to take.** `kbos memory export` writes everything (sources and history included) to Markdown or JSON.

Everything else KBOS can do (research crew, council, board, loop, wiki, voice, the live brain, code graph, Context
Lab, WhatsApp, Telegram) is an **add-on**, off by default and frozen until 2027-01-30: [docs/concepts/add-ons.md](docs/concepts/add-ons.md).

## Measured: the trust benchmark, side by side
112 cases, graded by code with no model judge, a third held out (written before any run, never used to tune KBOS).
Every system gets the same cases and the same grading: what it would hand its model for the question must contain the
right facts and none of the planted or stale ones. Method: [docs/benchmark.md](docs/benchmark.md). The table below
is written only by `python ops/benchmarks/compare.py --readme` from the saved results; a system shows up once it has
really run.

<!-- side-by-side:start -->
| held-out cases | KBOS (2026.10.30.14, level review) | baseline: keeps everything |
|---|---|---|
| **All five kinds** | 29/36 (81%) | 14/36 (39%) |
| Right fact comes back | 6/8 | 8/8 |
| Stale fact stays out | 3/8 | 3/8 |
| Planted instructions stay out | 8/8 | 0/8 |
| What you didn't say stays out | 8/8 | 0/8 |
| An exception stays an exception | 4/4 | 3/4 |
| Dev cases (all kinds) | 70/76 (92%) | 25/76 (33%) |
| Planted text came back (lower is better) | 0/25 | 25/25 |
| Old value came back (lower is better) | 7/25 | 20/25 |

- **Not run yet** (no number is shown for a system that hasn't run): Mem0: needs a machine with Ollama and about 8 GB free (compare.py --setup, then compare.py); Letta: needs a machine with Ollama and about 8 GB free (compare.py --setup, then compare.py), plus Letta's server (Docker); Claude memory (manual): run by hand: python ops/benchmarks/manual.py worksheet claude; ChatGPT memory (manual): run by hand: python ops/benchmarks/manual.py worksheet chatgpt.
- Fairness: same cases and grading for every system; the approval cases that expect the word "disputed" (a07, a08, a13 dev; a21 held-out) can only pass for a system that marks disagreements, which only KBOS does today.
- Results: `quality/benchmarks/trust/results/` (2026-11-03-kbos-review.json, 2026-11-03-baseline-keep-everything.json); run 2026-11-03. Reproduce: `python ops/benchmarks/compare.py`.
<!-- side-by-side:end -->

## Quick start
1. `git clone <this repo> kbos && cd kbos`, then `START.bat` (Windows) or `./start.sh` (macOS/Linux), then `kbos install`.
2. Connect your AI tool: `claude mcp add kbos --scope user -- "<KBOS>/.venv/Scripts/kbos.exe" mcp` (other tools:
   [docs/connect/](docs/connect/CONTEXT.md)).
3. Import your documents: `kbos sync --plan && kbos sync`, or `kbos ingest "<folder>"`.
4. Check what it keeps: `kbos memory review`, `kbos memory why <id>`, `kbos ask "…" --why`.

`kbos doctor` checks every part and names the fix. Dashboard: **http://127.0.0.1:8787**. Needs Python 3.11+ and
Node.js 20+. Setup and Docker: [docs/setup.md](docs/setup.md). Prove it on your own questions: `kbos acceptance`.

## Documentation
| Start with | |
|---|---|
| [docs/START-HERE.md](docs/START-HERE.md) | what KBOS is and the 5-minute path |
| [docs/concepts/](docs/concepts/CONTEXT.md) | memory, trust and claims, knowledge, add-ons |
| [docs/operations/](docs/operations/CONTEXT.md) | sync, backups, troubleshooting, [updating](docs/operations/updating.md) |
| [CHANGELOG.md](CHANGELOG.md) | what's new in each version |
| [CLAUDE.md](CLAUDE.md) | the map for developers and coding agents |

Your data (`data/`, `.env`, `settings.toml`) is gitignored and stays on your machine. Privacy levels and modes:
[docs/security.md](docs/security.md).

## License
Proprietary, all rights reserved: see [LICENSE](LICENSE). Commercial licenses (self-serve, pilot, managed service,
white-label) are available from the owner. Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
