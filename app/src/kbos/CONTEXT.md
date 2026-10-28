# app/src/kbos — backend map

## Purpose
The Python package: API, CLI, worker, and the services they share. Every entry point builds one
`Services` (`services.py`) so behavior is identical from the dashboard, terminal, WhatsApp, or evals.

## Subsystems (read only the one you need)
| Folder | Owns | Depends on |
|---|---|---|
| `storage/` | SQLite connection, migrations | nothing |
| `providers/` | Model adapters (OpenAI-compatible, Anthropic, stub) | config |
| `knowledge/` | Ingest, search, evidence packets, grounded answers | storage, providers, tools/web_search |
| `graphify/` | `kbos graphify <folder>`: a project folder → typed, provenance-labelled graph (graph.json, GRAPH_REPORT.md, graph.html) + explain/path/ask | knowledge (readers), providers (only `--infer`) |
| `wiki/` | LLM-maintained wiki: compile sources into linked markdown pages, index, log, lint | knowledge, providers |
| `neuro/` | Sleep consolidation (synapses, tags, insights, claims) + neuromodulators | memory, storage, providers |
| `memory/` | Selective memory, recall, briefing (also a standalone library) | storage, knowledge.search (terms only) |
| `context/` | Per-call context manifests | memory, knowledge |
| `judge/` | Jev subagent: calibrated go/no-go decisions (memory, evidence, citations, routing) | config, storage |
| `runtime/` | Runs, tasks, turn loop, roles, worker, events | everything above + tools |
| `connectors/` | Any MCP server as a connector: tools `<name>_<tool>`, sync into knowledge, import from Claude | config, knowledge, tools |
| `computer/` | This computer: read-only profile; access levels read/commands/full with approval-gated actions | config, knowledge, memory |
| `board/` | Shared board: people (+ board-only tokens), cards Inbox → Next → Doing → Waiting → Done; agent-ready + Next → a run; comments revise | runtime, storage |
| `tools/` | Tool registry + permissions; web, calendar, sandbox, artifacts, export | config, storage |
| `integrations/` | Notion, WhatsApp, Google | knowledge, tools |
| `evals/` | Eval runner + graders | services |
| `api/` | HTTP + SSE routes (thin) | services |
| `mcp/` | Claude bridge: MCP server (`kbos mcp` stdio, `/mcp` HTTP) exposing memory, knowledge, runs | services |
| `storage_remote/` | Telegram storage: chunked AES-256-GCM files in a private channel; run archive, nightly DB snapshot, eviction + restore (off until .env keys) | storage, jobs |
| `cli/` | `kbos` commands (thin) | services |

Top-level files: `paths.py` (every on-disk location, one line each), `config.py` (settings + `secret()`), `logging_setup.py` (redaction), `services.py` (wiring), `budget.py` (daily spend cap: background work pauses when the last 24 h reach `[budget]`), `jobs.py` (background jobs: one at a time via `data/job.lock`; a waiting job leaves `data/job.wanted` and a long job can `yield_turn()` to it, `job` progress events → dashboard Jobs panel, `/api/jobs`).

## Invariants
- `api/` and `cli/` contain no business logic — they validate and call services.
- Only `memory/` writes memories. Only `storage/` opens the database.
- No module reads a secret except through `config.secret()`.

## Verify
`.venv/Scripts/python -m pytest -q` (all providers mocked; no keys needed)
