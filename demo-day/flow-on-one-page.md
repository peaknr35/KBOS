# The flow on one page

**For an owner who runs several companies, I turn scattered documents, notes and chats into one trusted memory, so
the tools their team already uses answer with the source, and each company's information never mixes.**

![KBOS flow: sources go through the trust gate into one memory; retrieval picks the right tool; every AI tool reads it; the owner approves at three checkpoints](flow.svg)

| Stage | What happens | Kind | Who decides | Where it lives |
|---|---|---|---|---|
| **1. In** | Notes, PDFs, Word, Notion, code, read-only Gmail, meeting transcripts, saved sessions, and what you say | — | — | your folders stay where they are |
| **2. Sort** | Each imported folder gets an ICM map: every file's role (catalog, contract, factory, product, dead); junk, secrets and duplicates skipped | rule | code, no model | `knowledge/planner.py`, `knowledge/icm.py` |
| **3. The gate** | Who said it decides what it can change: your word becomes true; any other source is a **proposal**; planted instructions and secrets are refused | rule + **judgment (AI never)** | code, then **you, in review** | `memory/metamemory/admission.py` |
| **4. Keep** | One memory, one SQLite file on your computer: facts with source, date, trust and history; people and what's owed; one workspace per company | rule | — | `data/kbos.sqlite` (never in git) |
| **5. Find** | Pick the tool by the question: keyword for a named fact, meaning for a described one, linked records and the ICM map for people, counts and "the latest" | lookup | code | `knowledge/search.py`, `world/dossier.py` |
| **6. Out** | Every AI tool reads the same memory over MCP (Claude Code, Cursor, Codex…) or the OpenAI-style API; answers cite `[S1]`, `[S2]` or say "I don't know" | lookup, then the model writes | your AI tool | `mcp/`, `api/` |
| **Guard** | Before any AI action: no reading secrets, no changing KBOS from elsewhere, no company reaching into another's folder | rule | code | `guard/` |
| **→ Receiver** | The owner and their team ask their own questions and get cited answers; the first outside receiver is in [receiver and evidence](receiver-and-evidence.md) | — | the owner | — |

**Where the human stays (three checkpoints; the AI never does these):** approving what other sources proposed
(`kbos memory review`), approving any file move (`kbos icm apply`), and pressing send: KBOS drafts, it never sends,
books or pays.

**Built vs next:** everything in the table is built and tested. Not part of this capstone: the research crew, council,
voice, phone app and other extras listed in the main README.

## Steps the AI had to guess
From a fresh chat given only this folder and [try it](try-it.md), run on `[date]`. These are the missing details,
and each one is now fixed in the file named:

- `[guess 1, and where it is now written down]`
- `[guess 2, and where it is now written down]`
