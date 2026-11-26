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
| `phone/` | this phone (M63): what KBOS may take from your iPhone through Apple Shortcuts (off · capture · sync · act), notes as documents, suggested reminders | knowledge (ingest, capture), memory (due promises) |
| `troubleshoot/` | Guided troubleshooting (M58): playbooks whose checks rule causes in and out; a cause only when one is left and confirmed | knowledge (key terms), approved answers |
| `proof/` | Time saved, measured (M57): `timing.py` (baseline vs assisted timings, recurrence, cost per case, report → proof folder) | storage, onboard |
| `guard/` | the guard (M73 part 1): blocks secret reads, engine edits from other projects, and one company reaching into another's folder, as a PreToolUse hook | paths (only the hook) |
| `inbox/` | save now, process later (M73): the session-end hook saves your messages; later they become memory proposals, each file claimed once | storage, memory (observe), logging_setup |
| `graphify/` | `kbos graphify <folder>`: a project folder → typed, provenance-labelled graph (graph.json, GRAPH_REPORT.md, graph.html) + explain/path/ask | knowledge (readers), providers (only `--infer`) |
| `wiki/` | LLM-maintained wiki: compile sources into linked markdown pages, index, log, lint | knowledge, providers |
| `world/` | the people in your work (M73): people, organisations, meetings and what's owed both ways; one dictionary, one write gate (the owner's word applies, the rest is proposed), `kbos contacts`, `kbos owed`, the owner-only roll-up | storage |
| `vocab/` | the business vocabulary (M31): official terms + synonyms + types + named relations per scope, tagging on import, proposals with why, `kbos vocab`, MCP `vocabulary` | storage, knowledge.search, graphify (graph.py) |
| `neuro/` | The four neuromodulators (sleep moved to `memory/loop/` in M29) | storage |
| `lab/` | The adapter lab (M30): the learning ladder's last rung: eligibility, behaviour dataset, QLoRA prep for your own training env, compare / release / rollback in Ollama | memory (episodes), evals, providers |
| `contextlab/` | Context Lab (M34): the same graded questions under different context strategies (all, selected, selected + summary, KBOS's search, with / without an ICM folder) and perturbations; graded by code; the client context audit | providers, evals sandbox, storage ids |
| `security/` | the security crew (M43): a static audit of any folder (rules in factory/config/security/), variant hunting, local-only triage, and a GET-only probe of your own KBOS on 127.0.0.1 | api (routes and auth), brains.reflect (local model) |
| `brains/` | a brain of brains (M40–M41): every folder a brain built like the big one; event scopes, the tree, scoped stats, senses, nerves, optional local background thinking | storage, knowledge (project_for), vocab, wiki |
| `tokens.py` | real token counts (M39): tiktoken `o200k_base` when installed and its encoding is cached in data/cache/tiktoken, else the ÷4 estimate; never downloads by itself (`kbos tokens fetch`) | — |
| `memory/` | The cognitive loop, one folder per kind of memory: working, episodic, semantic, procedural, metamemory, retrieval, loop (sleep, reconsolidation), reports | storage, knowledge.search (terms only), providers (sleep) |
| `context/` | Per-call context manifests; context packs with verbatim needles once upstream material passes half the model's window (M67) | memory, knowledge |
| `observer/` | the session observer (M67): a background loop notices drift and stalls in a Claude Code session and prepares one short offer; a per-prompt hook shows it or stays silent; log-only until it earns speaking | session_brief, providers.embeddings (read-only) |
| `capsules/` | context capsules (M68): a receipt ID for every Claude Code answer (Stop hook, a pointer only) and saved context with an ID any AI can load (MCP, dashboard, paste, CTP), versions, labels, shares | storage, runtime.grants, session_brief |
| `judge/` | Jev subagent: calibrated go/no-go decisions (memory, evidence, citations, routing) | config, storage |
| `runtime/` | Runs, tasks, turn loop, roles, worker, events | everything above + tools |
| `connectors/` | Any MCP server as a connector: tools `<name>_<tool>`, sync into knowledge, import from Claude | config, knowledge, tools |
| `computer/` | This computer: read-only profile; access levels read/commands/full with approval-gated actions | config, knowledge, memory |
| `board/` | Shared board: people (+ board-only tokens), cards Inbox → Next → Doing → Waiting → Done; agent-ready + Next → a run; comments revise | runtime, storage |
| `proactive/` | KBOS speaks up (M47): promises due, work waiting on you, meeting prep, patterns; ranked, capped, quiet hours; home, Telegram, browser | memory, board, notify, calendar, knowledge |
| `review/` | `kbos review` (M54): an AI review of your diff that fails closed (local model by default), sensitive-path sign-off, the pre-push hook; rules shared with the GitHub check | providers, logging_setup |
| `voice/` | Talk to KBOS (M48): the versioned task ledger (stale results never spoken, stop ≠ cancel), one turn, local speech, an optional cloud realtime voice (Gemini Live), Telegram voice notes, `kbos listen`, `kbos voice compare` | board, runtime, knowledge, memory, judge, notify |
| `tools/` | Tool registry + permissions; web, calendar, sandbox, artifacts, export | config, storage |
| `integrations/` | Notion, WhatsApp, Google | knowledge, tools |
| `evals/` | Eval runner + graders | services |
| `api/` | HTTP + SSE routes (thin) | services |
| `mcp/` | Claude bridge: MCP server (`kbos mcp` stdio, `/mcp` HTTP) exposing memory, knowledge, runs | services |
| `storage_remote/` | Telegram storage: chunked AES-256-GCM files in a private channel; run archive, nightly DB snapshot, eviction + restore (off until .env keys) | storage, jobs |
| `cli/` | `kbos` commands (thin) | services |

Top-level files: `paths.py` (every on-disk location, one line each), `config.py` (settings + `secret()`), `logging_setup.py` (redaction; JSON log file `data/logs/kbos.log`), `observability.py` (request ids, `/metrics`, opt-in prompt capture), `privacy.py` (`[assistant]` profile block, policy flags, PII `Masker`, `outbound` / `leaves_machine` / `notice` (M64), `statement` (M65: what this install stores and where it goes)), `privacy_erase.py` (M65: erase everything about one person, preview → token → erase → a receipt without the name), `session_brief.py` (M66: `kbos context`, the session-start brief for the folder an AI tool starts in; sqlite3 + tomllib only, `python -m kbos context` skips the full CLI; `--as cursor|gemini` prints the JSON those hooks want), `folder_project.py` (the project a folder belongs to; `knowledge.project_for` re-exports it), `services.py` (wiring), `onboard.py` (the setup interview, M55: `STEPS` as data, machine facts, answers in `data/setup/answers.yaml`, `plan_changes` → comment-keeping settings edits, the proof folder seeded, `kbos acceptance` runs the owner's own questions live and records the score), `pitch.py` (`kbos pitch`, M55: reads the claim tables in `data/next-yes/work/`, keeps what the audience may see, drafts a pitch, flags numbers and sales words the folder can't back up; `seed()` creates the folder at install), `onboard.compare` / `add_evidence` (M57: the same questions with vs without KBOS; any measured result into the proof folder), `budget.py` (daily spend cap: background work pauses when the last 24 h reach `[budget]`), `jobs.py` (background jobs: one at a time via `data/job.lock`; a waiting job leaves `data/job.wanted` and a long job can `yield_turn()` to it; `Job(..., exclusive=False)` for work that never writes the database (a network upload), shown like any job but holding no slot, `job` progress events → dashboard Jobs panel, `/api/jobs`).

## Invariants
- `api/` and `cli/` contain no business logic — they validate and call services.
- Only `memory/` writes memories. Only `storage/` opens the database.
- No module reads a secret except through `config.secret()`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which). If the task is in a subfolder (`api/`, `board/`, `brains/`, `capsules/`, `cli/`…), read that folder's guide next and stop reading here.
- **Skip:** `../kbos.egg-info/`; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q` (all providers mocked; no keys needed)
