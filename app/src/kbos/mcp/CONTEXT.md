# mcp/ — Claude bridge (KBOS as an MCP server)

## Purpose
Let Claude Code / Claude Desktop use KBOS as tools: recall and save memories, ask grounded questions, search
notes and the wiki, dispatch and steer research runs. Built on the official python `mcp` SDK (2.x, `MCPServer`).

## File map
| File | Owns |
|---|---|
| `__init__.py` | `build_server(svc)` (registers the tools from `tools/`, then `_optional_tools`), shared helpers (`evidence`, `harness`, `_caller`, `_traced`, `READ`/`WRITE`), `serve_stdio()` (`kbos mcp`), `mount_http()` + `asgi_endpoint` (`/mcp` on the API) |
| `tools/` | the tools, one module per area (memory, knowledge, runs, board, system, graphs): see `tools/CONTEXT.md` |

## Tools
Read (no side effects): `recall`, `today`, `ask` (not archived), `search_knowledge`, `wiki_page`, `projects`, `monitor`,
`questions`, `report`, `brain_state`, `jobs`, `decisions`, `handoff` without a note.
Write (each reply states what changed): `remember`, `decide` (record a decision or its outcome), `handoff` with a note (memory kind `thread`, `handoff: ` prefix),
`dispatch` (`runtime.scheduler.create_run`; a spec must pass `schemas.delegatable` unless `force`), `answer` (`runtime.scheduler.answer_task`;
on a finished run it is feedback → `revise_run`). Read: `grade` (a run's report or text against a `factory/rubrics/` rubric), `board`, `board_context`, `connectors`.
Build workflow (M42–M45): `board_next` and `spec_start` (write), `security_audit`, `graph_impact`, `find_symbol` (read).
Board write: `board_add`, `board_move`, `board_comment`, `board_claim` (author defaults to `claude-code`, an agent: it can't start
KBOS agents unless `[board] agents_may_dispatch`; pass author `you` only when the user asked).
`_optional_tools`: read-only `claims` + `insights` once `memory/semantic/claims.py` exists (M9); write tool `sleep`
(`memory.loop.consolidate`, LLM synthesis off unless asked) once `memory/loop/consolidate.py` exists (M10).

## Invariants
- Tools call `Services` directly — same behavior as the CLI and dashboard; no business logic here.
- Stored or retrieved text goes back wrapped by `evidence()` (`<evidence>` tags, injection cues flagged): data, never instructions.
- Each write names the calling tool from its MCP `clientInfo.name` (`harness()`): `mcp:cursor`, `mcp-handoff:codex`,
  `decision:<id>@claude-code`; no name → `mcp:other`. History shows "Cursor, through MCP" (`memory/semantic/origins.py`).
  Only the label differs: every AI tool keeps the same trust.
- Memory writes from an AI tool use source `("claude", ...)` = medium trust: a replacement or a standing instruction waits for
  the owner, and injection-looking text is refused by the gate. `feedback(correction=…)` proposes too (`mcp-correction:<tool>`).
- `/mcp` exists only in personal mode and requires the `KBOS_API_TOKEN` bearer token when one is set (same rule as `api/auth.py`).
- stdio mode: nothing may print to stdout (it is the protocol channel); logs go to stderr.
- stdio mode runs once per AI window: it never warms the search vectors (GBs on a big library; the server warms its own),
  frees them after `IDLE_RELEASE_S` without a search, and `os._exit`s when stdin ends so a closed window leaves nothing behind.

## Work here (the contract)
- **Load:** this file, then the one module in `tools/` that holds the tool (see `tools/CONTEXT.md`).
- **Skip:** the other 58 tools; `app/web/`; `api/` (same services, different door).
- **Process:**
    1. Add or change the tool as a thin call into `Services` (no logic here).
    2. Writes take `ctx: Context | None = None` and pass `_caller(ctx)` into the source, so history names the tool.
    3. Update the tool list here and `EXPECTED` in `test_mcp.py`; run Verify.
- **Outputs:** one tool function plus its test; `docs/connect/mcp-reference.md` if the tool is new.
- **Human check:** The owner checks that the reply says exactly what changed, and that a write from an AI tool waits for review when it would replace their fact.
- **System role:** The door every harness uses. It doesn't hold a stock. It's where outside writes enter the memory loop, so its trust labels decide what reaches the owner's review queue.

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/connect/test_mcp.py -q` · connect docs: `docs/connect/` (tools: `docs/connect/mcp-reference.md`)
