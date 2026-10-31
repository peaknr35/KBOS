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
| `web_search.py` | SearXNG / Tavily / Brave search; `fetch_page` with private-address (SSRF) blocking on every redirect hop; each request goes to the exact address that was checked (no DNS rebinding) |
| `calendar.py` | local calendar + iCal feeds + optional Google; idempotent `create_event` |
| `sandbox.py` | client for the `app/sandbox/` container |
| `html_artifact.py` | single-file HTML artifacts (external scripts/styles stripped; served with a sandbox CSP) |
| `alphaxiv.py` | MCP client for the alphaXiv paper corpus: `paper_search`, `paper_read`, `paper_ask`, `paper_code`, `researcher_lookup`, `paper_save` (approval); Bearer key `ALPHAXIV_API_KEY` |
| `actions.py` | action tools in a run's workspace `data/runs/<id>/files/` (paths can't escape it): `http_request` (public hosts; non-GET asks you), `sheet_read` / `sheet_write`, `sqlite_query` (writes ask you), `write_output` (a deliverable file for the run's Files gallery); `outputs` / `missing_outputs` (what a team seat still owes); `record_debt` (M44: a shortcut on purpose → the debt ledger), `find_symbol` (M45: name → kind, file:line, used-by count from the code graph) |
| `codemode.py` | code mode (M51): `find_tools` (signatures by need, incl. connectors and plugins), `run_tool_script` (a script in the sandbox calls tools through the gateway with a one-time token; only its prints and evidence return), `gateway_call` (refuses tools needing approval, computer tools, more than 20 calls or 30 s) |
| `gdocs.py` | report → Google Doc (Drive upload with conversion) or downloadable HTML |

## Add a tool
Write `async def _name(svc, args, ctx) -> {"summary", "content", "evidence"?}` in `__init__.py` (or its own module),
register it in `build_registry`, add it to `permissions.yaml`, allow it on a persona, add a test.

## Verify
`pytest quality/tests/unit/test_tools.py`
