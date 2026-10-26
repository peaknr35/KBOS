# Claude Desktop

1. Claude Desktop → **Settings → Developer → Edit Config**. This opens `claude_desktop_config.json`.
2. Add KBOS under `mcpServers` (keep any servers already there):
   ```json
   {
     "mcpServers": {
       "kbos": {
         "command": "C:\\path\\to\\KBOS\\.venv\\Scripts\\kbos.exe",
         "args": ["mcp"]
       }
     }
   }
   ```
   On Windows, double every backslash in the path. On macOS/Linux use `/path/to/KBOS/.venv/bin/kbos`.
3. Quit and reopen Claude Desktop. The tools icon in the chat box lists the KBOS tools.

Try: "What's on my plate today?" (uses `today`) or "Ask my notes what we decided about pricing."

KBOS never edits your Claude config files; you add these lines yourself. Tool list: [mcp-reference.md](mcp-reference.md).
