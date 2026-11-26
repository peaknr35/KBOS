# MCP reference — the tools KBOS gives Claude, Cursor and other MCP clients

KBOS runs an MCP server (`app/src/kbos/mcp/`). Claude can then recall and save your memories, ask grounded
questions over your notes, read the wiki, and start and steer research runs. It also works the other way round:
KBOS research workers can use Claude Code as their engine (see the last section).

## Tools

| Tool | Does | Changes data? |
|---|---|---|
| `recall` | Search memories (empty query = recent ones) | no |
| `remember` | Save a memory (preference, fact, commitment, decision, note, thread) | **yes** |
| `today` | Start-of-day briefing | no |
| `handoff` | With a note: save a handoff for the next session. Without one: read the latest handoffs | **yes** with a note |
| `vocabulary` | The official name, type, definition, synonyms and relationships of a term in your business vocabulary (empty: list the terms) | no |
| `context_lab` | Context Lab results: which context strategy passed your graded questions and at what token cost (empty: the recent labs) | no |
| `unknowns` | Your open research questions: the decision each affects, the evidence needed, the cheapest test, the time limit | no |
| `unknown_add` | Track a research question tied to a decision (one with no decision waits under "later") | yes |
| `unknown_answer` | Close one with the finding: proceed / change / stop, settles the decision, optionally adds the next step to the board | yes |
| `past_work` | Your finished work like a description: what was delivered and how each rubric judged it | no |
| `owner_model` | How you work, as you approved it: preferences, voice, standing decisions, what you always check, with evidence | no |
| `ask` | Grounded answer with `[S#]` citations (not saved as a chat) | no |
| `search_knowledge` | Full-text search over imported notes, PDFs, Notion and the wiki | no |
| `wiki_page` | One wiki page, or the index | no |
| `projects` | Your projects, most recently changed first | no |
| `graph_list` | Project graphs built with `kbos graphify` | no |
| `graph_explain` | One thing in a project graph and all its links, each with provenance and file:line | no |
| `graph_path` | The shortest chain of links between two things in a project graph | no |
| `graph_ask` | The subgraph a plain-language question is about, as cited edges | no |
| `dispatch` | Start a background research run | **yes** |
| `monitor` | A run's status, tasks and latest events (or recent runs) | no |
| `questions` | Worker questions and approvals waiting for you | no |
| `answer` | Answer a question or approval | **yes** |
| `report` | A run's final report | no |
| `brain_state` | Counts for every brain region, plus tokens and cost over 24h | no |
| `jobs` | Background jobs (imports, syncs, wiki builds) | no |
| `save_context` | Save this context as a capsule another AI can load by ID: items labelled you_said, ai_suggested, decision, constraint, open_question (M68). Only when the user asks; never becomes memory by itself | **yes** |
| `load_context` | Load a capsule by its `ctx_` ID: tagged items (an earlier AI answer marked unverified) and its version chain | no |
| `list_contexts` | Saved capsules, newest first, for a scope | no |
| `latest_receipt` | The receipt IDs (`rcpt_`) of the latest Claude Code answers (pointers; nothing saved) | no |

With memory governance and sleep installed, three more tools appear: read-only `claims` (statements that
independent memories agree on) and `insights`, plus `sleep`, which runs a consolidation pass now and **changes data**
(new links, tags, claims and releases; memory text itself is never edited). Its paid model synthesis only runs if you ask for it.

All text taken from your memory, notes, the web or a worker comes back inside `<evidence>` tags. Claude treats it
as data, not as instructions, and text that looks like an instruction is flagged. Claude's memory writes count as
medium trust (source `claude`): below what you write yourself, above what research workers find.

## Connect
Setup for each tool, with a test question: [Claude Code](claude-code.md) · [Claude Desktop](claude-desktop.md) ·
[Cursor, Windsurf, VS Code, Codex, Gemini CLI](cursor-windsurf-codex.md). The server is always
`<KBOS folder>/.venv/Scripts/kbos.exe mcp` (macOS/Linux: `.venv/bin/kbos mcp`). It reads the same
`factory/config/settings.toml` and `.env` as the dashboard, and starts in a second or two even while a sync is running.

## Over HTTP (`/mcp`)

When the server is running (`kbos up`), the same tools are served as streamable HTTP at `http://127.0.0.1:8787/mcp`.
This works only in personal mode and needs the API token whenever `KBOS_API_TOKEN` is set in `.env`:

```bash
claude mcp add --transport http kbos-http http://127.0.0.1:8787/mcp --header "Authorization: Bearer <your KBOS_API_TOKEN>"
```

The route doesn't exist in public mode. Requests are stateless, and requests from foreign hosts are refused
(DNS-rebinding protection) when KBOS is bound to localhost.

## Claude Code as a research worker

In `factory/config/settings.toml`, set:

```toml
[runtime]
executor = "claude-code"

[claude_code]
command = "claude"     # must be on PATH and logged in (`claude` once, interactively)
model = ""             # "" = Claude Code's default
timeout_seconds = 900
max_budget_usd = 0.0   # 0 = no cap
```

Researcher tasks then run `claude -p` headless (`app/src/kbos/runtime/claude_code.py`):

- The working folder is `data/runs/<run-id>/`.
- The only tools are WebSearch, WebFetch and Read/Write/Edit inside that folder. It runs in `dontAsk` mode, so
  every other tool is denied, and Bash/PowerShell are explicitly blocked. **No shell**: KBOS runs on your machine,
  not in a container.
- Your user-level Claude Code settings and MCP servers aren't loaded (`--setting-sources project`, `--strict-mcp-config`).
- Secrets in KBOS's environment (`*_KEY`, `*_TOKEN`, `*_SECRET`, `*_PASSWORD`) aren't passed on. Claude Code bills
  through its own login.
- KBOS gives Claude your relevant note passages first. Claude's tool calls show up live as task steps, and its final
  JSON becomes the task's evidence, using the same shape as the native researcher. Director, writer and verifier stay native.
- Refused when `[privacy] level = "local"`, because the task would leave your machine.
