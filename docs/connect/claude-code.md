# Claude Code

## Connect (once)
In any terminal, with your KBOS folder's path:
```bash
claude mcp add kbos --scope user -- "<KBOS folder>/.venv/Scripts/kbos.exe" mcp
```
On macOS/Linux the command is `"<KBOS folder>/.venv/bin/kbos" mcp`. `kbos install` prints this line with your real
path filled in. `--scope user` makes KBOS available in every project; drop it to add it to the current project only.

Check: `claude mcp list` shows `kbos ✓ connected`. Inside a session, `/mcp` shows its tools and can reconnect it.

## Try it
- "What am I working on lately?" (uses `projects`)
- "What do you know about my preferences for reports?" (uses `recall`)
- "Search my notes for the ledger decision and cite the source." (uses `search_knowledge` / `ask`)
- "Remember that I prefer metric units." (uses `remember`; saved at medium trust, since Claude wrote it, not you.
  Raise it with *Trust it* on the Memory screen)

## Good to know
- No server needed for memory and knowledge tools. Research started with `dispatch` needs a worker running (`kbos up`).
- The bridge reads the same `.env` and `factory/config/settings.toml` as the dashboard.
- Make Claude use it without asking: add a line to your global `CLAUDE.md` such as
  "Before answering questions about my projects or preferences, check the kbos MCP tools."
- All tools and the HTTP transport: [mcp-reference.md](mcp-reference.md).
