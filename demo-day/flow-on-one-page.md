# The flow on one page

![KBOS flow: sources go through the trust gate into one memory; retrieval picks the right tool; every AI tool reads it; the owner approves at three checkpoints](flow.svg)

| Stage | What happens | Who decides | Where it lives |
|---|---|---|---|
| **1. In** | Notes, PDFs, Word, Notion, code, read-only Gmail, meeting transcripts, saved sessions, and what you say | — | your folders stay where they are |
| **2. Sort** | Each imported folder gets an ICM map: every file's role (catalog, contract, factory, product, dead); junk, secrets and duplicates skipped | code, no model | `knowledge/planner.py`, `knowledge/icm.py` |
| **3. The gate** | Who said it decides what it can change: your word becomes true; any other source is a **proposal**; planted instructions and secrets are refused | code + your **review** | `memory/metamemory/admission.py` |
| **4. Keep** | One memory, one SQLite file on your computer: facts with source, date, trust and history; people and what's owed; one workspace per company | — | `data/kbos.sqlite` (never in git) |
| **5. Find** | Pick the tool by the question: keyword for a named fact, meaning for a described one, linked records and the ICM map for people, counts and "the latest" | code | `knowledge/search.py`, `world/dossier.py` |
| **6. Out** | Every AI tool reads the same memory over MCP (Claude Code, Cursor, Codex…) or the OpenAI-style API; answers cite `[S1]`, `[S2]` or say "I don't know" | your AI tool | `mcp/`, `api/` |
| **Guard** | Before any AI action: no reading secrets, no changing KBOS from elsewhere, no company reaching into another's folder | code | `guard/` |

**Where the human stays (three checkpoints):** approving what other sources proposed (`kbos memory review`), approving
any file move (`kbos icm apply`), and pressing send: KBOS drafts, it never sends, books or pays.
