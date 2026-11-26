# Cursor, Windsurf, VS Code, Codex, Gemini CLI, Claude Desktop

One command plugs KBOS into the tool. It shows the change, asks y/N, keeps a `.bak` of the file, and never doubles an
entry that is already there:

```bash
kbos connect cursor
```

Swap `cursor` for `codex`, `windsurf`, `claude-desktop`, `gemini` or `vscode`, or use `kbos connect --all` for every
tool whose config folder exists on this computer. Add `--yes` to skip the question. Restart the tool, then ask: "What
did I decide about the database for project X? Check my KBOS memory."

Add `--hook` so each session starts with your KBOS brief (or, where a tool has no hook for that, a short rule telling it
to recall from kbos first):

| Tool | MCP entry goes in | `--hook` adds |
|---|---|---|
| Codex CLI | `~/.codex/config.toml` | SessionStart brief, UserPromptSubmit observer, Stop receipt in `~/.codex/hooks.json` (Codex asks you to trust them once: `/hooks`) |
| Cursor | `~/.cursor/mcp.json` | `sessionStart` brief in `~/.cursor/hooks.json` (Cursor's prompt hook can't add context, so only the brief) |
| Gemini CLI | `~/.gemini/settings.json` | `SessionStart` brief in the same file |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` | a marked rules block in `~/.codeium/windsurf/memories/global_rules.md` (Cascade hooks can't add context) |
| VS Code (Copilot agent mode) | your user `mcp.json` (`%APPDATA%\Code\User\mcp.json`) | a user instructions file `prompts/kbos.instructions.md` next to it (agent hooks are still in preview) |
| Claude Desktop | `claude_desktop_config.json` | nothing: no hooks; the kbos server already tells it to recall first |

Undo: `kbos connect <tool> --remove` takes out everything KBOS wrote for that tool; `--hook --remove` only the
hooks or rules. `kbos up` keeps the hooks and rules current (a moved folder, a rebuilt `.venv`), only for tools you
connected. `kbos doctor` checks every installed tool: a working KBOS entry, one that points at another install, and
stale hooks, each with its fix command.

Gemini CLI note: Google replaced Gemini CLI with Antigravity CLI on 18 June 2026. The entry and hook still work for
Gemini CLI installs.

## By hand (fallback)
If the tool's file has comments (JSONC) KBOS won't rewrite it, and you add the block yourself. The server is always the
same: command `<KBOS folder>/.venv/Scripts/kbos.exe` (macOS/Linux: `<KBOS folder>/.venv/bin/kbos`) with the single
argument `mcp`. Only the config file differs.

| Tool | File | Shape |
|---|---|---|
| Cursor | `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project) | `mcpServers` JSON below |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` | `mcpServers` JSON below |
| Gemini CLI | `~/.gemini/settings.json` | `mcpServers` JSON below |
| Claude Desktop | `claude_desktop_config.json` ([claude-desktop.md](claude-desktop.md)) | `mcpServers` JSON below |
| VS Code (Copilot agent mode) | user `mcp.json` or `.vscode/mcp.json` | same block, but the top-level key is `servers` |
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

Restart the tool after editing.

## Coding agents working *on* KBOS
This repo's `AGENTS.md` points every agent at `CLAUDE.md`, the single routing file. Agents should read only the folder
their task needs (each has a `CONTEXT.md`).
