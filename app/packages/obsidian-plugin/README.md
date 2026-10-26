# KBOS for Obsidian

Commands (Ctrl/Cmd+P → "KBOS"):
- **Ask KBOS** — asks your knowledge base; the cited answer is inserted at the cursor as a callout + sources.
- **Send current note to KBOS** — indexes the note (re-sending updates it; unchanged notes are skipped).
- **Remember selection** — saves the selected text as a memory.
- **Insert today's briefing** — focus, calendar, open threads (as checkboxes), questions waiting for you.

## Install (manual)
```bash
cd packages/obsidian-plugin && npm install && npm run build
```
Copy `manifest.json` and `main.js` into `<your vault>/.obsidian/plugins/kbos/`, enable **KBOS** under
Settings → Community plugins, then set the server URL and API token (`KBOS_API_TOKEN` from `.env`).

Tip: for whole-vault indexing use `kbos ingest obsidian` (set `[knowledge] obsidian_vault`) — the plugin is for
in-the-moment use.
