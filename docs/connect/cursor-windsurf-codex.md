# Cursor, Windsurf, VS Code, Codex, Gemini CLI

All of them speak MCP. The server is always the same: command `<KBOS folder>/.venv/Scripts/kbos.exe` (macOS/Linux:
`<KBOS folder>/.venv/bin/kbos`) with the single argument `mcp`. Only the config file differs.

| Tool | File | Shape |
|---|---|---|
| Cursor | `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project) | `mcpServers` JSON below |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` | `mcpServers` JSON below |
| Gemini CLI | `~/.gemini/settings.json` | `mcpServers` JSON below |
| VS Code (Copilot agent mode) | `.vscode/mcp.json` | same block, but the top-level key is `servers` |
| Codex CLI | `~/.codex/config.toml` | TOML below |

```json
{
  "mcpServers": {
    "kbos": { "command": "C:\\path\\to\\KBOS\\.venv\\Scripts\\kbos.exe", "args": ["mcp"] }
  }
}
```

```toml
[mcp_servers.kbos]
command = "C:\\path\\to\\KBOS\\.venv\\Scripts\\kbos.exe"
args = ["mcp"]
```

Restart the tool after editing. Then ask: "Use kbos to find what I decided about the database for project X."

## Coding agents working *on* KBOS
This repo's `AGENTS.md` points every agent at `CLAUDE.md`, the single routing file. Agents should read only the folder
their task needs (each has a `CONTEXT.md`).
