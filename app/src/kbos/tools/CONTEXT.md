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
| `gdocs.py` | report → Google Doc (Drive upload with conversion) or downloadable HTML |

## Add a tool
Write `async def _name(svc, args, ctx) -> {"summary", "content", "evidence"?}` in `__init__.py` (or its own module),
register it in `build_registry`, add it to `permissions.yaml`, allow it on a persona, add a test.

## Verify
`pytest quality/tests/unit/test_tools.py`
