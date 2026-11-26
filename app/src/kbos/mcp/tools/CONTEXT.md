# mcp/tools/ — the MCP tools, one module per area

## Purpose
The tools every AI tool (Claude Code, Cursor, Codex…) calls on KBOS. Split out of `mcp/__init__.py` `build_server` on
2026-11-11 (moves only). Each module has one `register(tool, svc, _here, _away)` that defines its tools as nested
functions; `build_server` calls them in order. The optional tools (claims, insights, sleep, context capsules) stay in
`mcp/__init__.py` `_optional_tools`.

## File map
| File | Tools |
|---|---|
| `memory.py` | recall, remember, memory_review, decisions, decide, today, handoff |
| `people.py` | who (a person's dossier), owed (what's open with people in this workspace); no cross-company tool on purpose |
| `knowledge.py` | ask, search_knowledge, wiki_page, icm_map (the ICM map of an ingested folder; read-only) |
| `runs.py` | dispatch, monitor, questions, answer, report, grade, feedback, teams, council, loop and the other run tools |
| `board.py` | board, board_context, board_add, board_move, board_comment, board_claim, board_next, spec_start |
| `system.py` | brain_state, projects, jobs |
| `graphs.py` | graph_list, graph_explain, graph_path, graph_ask, graph_impact, find_symbol |

## Work here (the contract)
- **Load:** this file, then the one module that holds the tool, and `mcp/__init__.py` only for shared helpers
  (`evidence`, `_caller`, `READ` / `WRITE`, `_traced`).
- **Skip:** the other five modules; `api/` (same services, different door).
- **Process:**
    1. Keep a tool a thin call into `Services`; wrap stored or retrieved text with `evidence()`.
    2. A write takes `ctx: Context | None = None` and passes `_caller(ctx)` into its source, so history names the tool.
       Keep `from mcp.server.mcpserver import Context` at the top of the module: the SDK reads tool type hints from
       module globals (removing it crashes the server at start).
    3. Shared helpers are imported inside `register()` from `..` (no import cycle).
    4. A new tool: add it to `EXPECTED` in `quality/tests/unit/connect/test_mcp.py`; run Verify.
- **Outputs:** one nested tool function plus its test; this table if a module's tools change.
- **Human check:** the owner asks the tool once from a connected AI and reads the reply: it says what changed, and an
  AI's write that would replace their fact waits for review.
- **System role:** no stock. Every outside write into memory enters here, so these trust labels decide what reaches the
  owner's review queue (P1, P7 in `docs/principles.md`).

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/connect/test_mcp.py quality/tests/unit/connect/test_mcp_writer.py quality/tests/unit/memory/test_correction_trust.py` ·
`kbos doctor --only "MCP bridge"`
