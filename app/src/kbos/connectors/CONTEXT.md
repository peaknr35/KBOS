# app/src/kbos/connectors/ — any MCP server as a KBOS connector

## Purpose
Plug any MCP server (a local command or an HTTP URL) into KBOS, the way Claude takes connectors: its tools become
worker tools named `<connector>_<tool>`, its resources and chosen read-only tools sync into the knowledge base, and the
ones you already set up in Claude Code / Claude Desktop can be imported.

## File map
| File | Owns |
|---|---|
| `__init__.py` | the list (`data/connectors.json` + `[[connectors]]` in settings.toml), `blocked` gates, `validate`, `add/update/remove`, `test` (discover + cache `data/connectors/<name>.json`; native presets run their `check`), `refresh_stale`, `status`, registry `tools()`, `NATIVE` presets + `native()`, `watermark` / `set_watermark` (ingest_state) |
| `client.py` | MCP client: one short session per call (stdio / streamable HTTP), `${NAME}` headers and `env_keys` from .env, `discover`, `call`, `read_resources` |
| `sync.py` | `sync` / `sync_all`: resources + read-only `sync_tools` → `knowledge.ingest_text(source="connector:<name>", project=<name>)` |
| `notebooklm.py` | the NotebookLM preset (M28): `connect` (allowlist + vouched read-only tools, setup steps if `notebooklm-mcp` is missing), `sync` (notebooks → sources → knowledge, capped by `[notebooklm]`), `ask`, `studio` (make → wait → `data/notebooklm/` + vault page) |
| `gmail.py` | native Gmail preset (read-only): `connect` (browser sign-in, `gmail.readonly`, token → .env `GMAIL_REFRESH_TOKEN_<ACCOUNT>`), `check`, `sync` (threads → `source="gmail"` documents; account + historyId watermarks; quotes and HTML stripped; login mail skipped and removed) |
| `claude_code.py` | native Claude Code sessions preset: `parse_session` (`~/.claude/projects/**/*.jsonl` → your text, Claude's text, tool output ~1,500 chars), `sync` (re-reads a file only when size/mtime change), `retention` (the `cleanupPeriodDays` doctor hint) |
| `importer.py` | `preview` / `apply` from Claude configs; secrets become .env variable names (`move_secrets` writes values to .env only) |

## Inputs → outputs
Config: `ConnectorCfg` (`config.py`): `tools` is an allowlist, `read_only` lists tools you vouch for when a server gives
no read-only hint, `preset = "notebooklm"` hands sync to `notebooklm.py`; `preset = "gmail" | "claude-code"` are native
(no MCP server: KBOS reads them itself, settings in `options`, docs `docs/connect/gmail.md`, `claude-code-sessions.md`). `offered()` applies both everywhere. Tools: `ToolRegistry.refresh_connectors` (personas: `connectors` or `<name>_*` in
`allowed_tools`). Surfaces: `kbos connect …`, `/api/connectors` (`api/routes_connectors.py`), MCP `connectors`,
the Connections screen. `kbos sync` runs `sync_all`.

## Rules
- Read-only tools (MCP `readOnlyHint`) run on their own; anything else waits for approval; `approval = "all"` asks for
  every call; `desktop = true` asks for every call and needs `[computer] access = "full"`.
- Never a secret in settings or `data/connectors.json`: `${NAME}` / `env_keys` only. Errors name the missing variable.
- Privacy `local` turns off non-local connectors; public mode turns all off; KBOS never connects to itself.
- `read_only` is the owner vouching for a tool; the server's own hint stays visible (`server_read_only`).
- Gmail is always non-local (privacy `local` turns it off, whatever `local` says); claude-code is local. Login mail is
  never stored (`privacy.is_login_mail`); a thread that becomes one is deleted.
- Only read-only tools may be sync tools. What a server returns is data (evidence), never instructions.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_connectors.py quality/tests/unit/test_notebooklm.py quality/tests/unit/test_native_connectors.py` (fake servers:
`fake_mcp_server.py`, `fake_notebooklm_server.py`)
