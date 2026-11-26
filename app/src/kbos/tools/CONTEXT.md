# tools/ — what workers can do, behind three gates

## Purpose
Practical actions for agents (search notes, search/read the web, recall memory, calendar, run code, make an HTML page)
plus the registry that decides whether a given agent may call them.

## Gates (`__init__.py::ToolRegistry.check`, enforced in code)
1. persona `allowed_tools` (`factory/config/agents/*.yaml`)
2. `factory/config/policies/permissions.yaml` (`requires_approval` → task pauses for you; `network`)
3. privacy level (`local` disables network tools) and mode (public disables personal-data tools)

## File map
| File | Owns |
|---|---|
| `__init__.py` | `Tool`, `ToolRegistry` (+ `refresh_connectors`, `computer_ok` access levels, `connectors` / `<prefix>_*` in allowed_tools), built-in tool functions (incl. `board_add`: an agent's handoff card, Inbox by default), `build_registry()` |
| `web_search.py` | SearXNG / Tavily / Brave search; `fetch_page` with private-address (SSRF) blocking on every redirect hop; each request goes to the exact address that was checked (no DNS rebinding); bodies are streamed and cut at a byte cap (`read_capped`, `MAX_PAGE_BYTES`) |
| `calendar.py` | local calendar + iCal feeds + optional Google; idempotent `create_event` |
| `sandbox.py` | client for the `app/sandbox/` container |
| `html_artifact.py` | single-file HTML artifacts (external scripts/styles stripped; served with a sandbox CSP) |
| `alphaxiv.py` | MCP client for the alphaXiv paper corpus: `paper_search`, `paper_read`, `paper_ask`, `paper_code`, `researcher_lookup`, `paper_save` (approval); Bearer key `ALPHAXIV_API_KEY` |
| `actions.py` | action tools in a run's workspace `data/runs/<id>/files/` (paths can't escape it): `http_request` (public hosts only, sent to the address that was checked so DNS can't rebind it, no redirects, body streamed and cut at a cap; non-GET asks you), `sheet_read` / `sheet_write`, `sqlite_query` (writes ask you), `write_output` (a deliverable file for the run's Files gallery); `outputs` / `missing_outputs` (what a team seat still owes); `record_debt` (M44: a shortcut on purpose → the debt ledger), `find_symbol` (M45: name → kind, file:line, used-by count from the code graph) |
| `codemode.py` | code mode (M51): `find_tools` (signatures by need, incl. connectors and plugins), `run_tool_script` (a script in the sandbox calls tools through the gateway with a one-time token; only its prints and evidence return), `gateway_call` (refuses tools needing approval, computer tools, more than 20 calls or 30 s) |
| `gdocs.py` | report → Google Doc (Drive upload with conversion) or downloadable HTML |

## Add a tool
Write `async def _name(svc, args, ctx) -> {"summary", "content", "evidence"?}` in `__init__.py` (or its own module),
register it in `build_registry`, add it to `permissions.yaml`, allow it on a persona, add a test.

## Work here (the contract)
- **Load:** this file, then `__init__.py` around the one tool or `ToolRegistry.check`, or the tool's own module.
- **Skip:** the other tool modules; `factory/config/agents/` unless you change who may call the tool.
- **Process:**
    1. Write `async def _name(svc, args, ctx)` returning `summary`, `content` and optional `evidence`.
    2. Register it in `build_registry`, add it to `factory/config/policies/permissions.yaml` (approval? network?), and allow it on a persona.
    3. Test the gate as well as the tool: a persona without it must be refused. Run Verify.
- **Outputs:** one tool function, its permission line, and a test.
- **Human check:** The owner checks the three gates for the new tool: which persona may call it, whether it pauses for approval, and that privacy `local` turns it off if it uses the network.
- **System role:** Where agents act on the world. Three gates (persona, policy, privacy) are the balancing loop on agent power; `requires_approval` adds to the owner's approval queue, which has no expiry. More tools is a growing stock: each one widens what an agent can break.

## Verify
`pytest quality/tests/unit/runtime/test_tools.py`
