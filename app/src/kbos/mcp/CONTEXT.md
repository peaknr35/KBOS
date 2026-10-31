# mcp/ — Claude bridge (KBOS as an MCP server)

## Purpose
Let Claude Code / Claude Desktop use KBOS as tools: recall and save memories, ask grounded questions, search
notes and the wiki, dispatch and steer research runs. Built on the official python `mcp` SDK (2.x, `MCPServer`).

## File map
| File | Owns |
|---|---|
| `__init__.py` | `build_server(svc)` (all tools), `serve_stdio()` (`kbos mcp`), `mount_http()` + `asgi_endpoint` (`/mcp` on the API) |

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
- Memory writes from Claude use source `("claude", ...)` = low trust, so injection-looking text is refused by `memory.policy.gate`.
- `/mcp` exists only in personal mode and requires the `KBOS_API_TOKEN` bearer token when one is set (same rule as `api/auth.py`).
- stdio mode: nothing may print to stdout (it is the protocol channel); logs go to stderr.

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/test_mcp.py -q` · connect docs: `docs/connect/` (tools: `docs/connect/mcp-reference.md`)
