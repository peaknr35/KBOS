# The KBOS foundation

**A memory that knows you, your work and your companies, runs on your computer, and shows how every part works.**
KBOS is not a chat window over your notes. It's the layer under every AI tool you use, so each one gets the right
context at the right moment, keeps what matters, and stays safe. Install it, learn how it thinks, and build on it.

## Who it's for
People who want real work out of AI: running a business (or five), building apps, managing clients, research,
workflows that run while you sleep. All of it only works when the AI has the right context, can find it again, grows
with you instead of forgetting, and keeps one company's facts out of another's work.

## The idea in one line: context is memory
A model only knows the text in front of it on one call. Everything else is gone unless it was written to a file and
found again. So memory is two jobs:

1. **Recording**: deciding what gets written down, and what's allowed to become true.
2. **Retrieving**: getting the right piece back into the window on the turn it's needed, and nothing more.

More text is not better. Recall drops as the window fills (Anthropic calls it context rot), facts in the middle of a
long window are recalled worst (Liu et al., 2023, *Lost in the Middle*), and one wrong fact gets re-read and built on
every turn. Every token is paid for again on every call. A good memory loads less, not more.

## How KBOS does the two jobs

### Recording: who said it decides what it can change
| Rule | In KBOS |
|---|---|
| Keep the raw source; the model never edits it | `kbos ingest`: documents stay as they are; what's condensed from them cites them |
| Your word wins; everyone else proposes | another tool, a document or someone else's words wait in `kbos memory review` |
| A changed fact keeps its date | old values stay as history: `kbos recall "…" --as-of 2026-03-01` |
| Every fact says where it came from | `kbos memory why <id>`: who said it, when, who approved it |
| Nothing goes stale in silence | facts not confirmed in six months are asked about, never dropped |

### Retrieving: pick the tool by the question
| The question | Best tool | In KBOS |
|---|---|---|
| A fact you can name a word for | keyword search | full-text search (SQLite FTS5) inside `kbos ask` and MCP `search_knowledge` |
| A fact you can only describe, in a big pile | search by meaning | semantic search (when turned on), fused with keyword search in the same call |
| Many facts across pages, a count, the latest | linked records | memories with dates and trust (`kbos recall`), the project graph (`kbos graphify <folder>`) |

Two rules make the tools cheap:
- **Load only what this step needs.** Every folder has a `CONTEXT.md` that says what to read and what to skip
  (the Interpretable Context Methodology); the root `CLAUDE.md` routes and stays small. `python ops/scripts/check_icm.py`
  fails if a folder stops explaining itself.
- **Every page says what it is.** Answers cite `[S1]`, `[S2]`…; every memory carries its source, date and trust;
  `kbos ask "…" --why` lists what was used and what was left out.

## Four tests that keep it honest as it grows
A layout doesn't win retrieval; native search finds a named fact in any tidy folder. What the structure decides is
whether it still works in a year:

1. **Does the folder still work over time?** One job per folder, checked on every change (`check_icm.py`).
2. **Has the start file stayed small?** `CLAUDE.md` routes in about 50 lines; it never holds content.
3. **Does each page say who wrote it, and from what?** Sources, trust and approvals on every memory and answer.
4. **Does a changed fact still show its date?** History is kept and searchable by date, never overwritten.

## What's in it today
- Grounded answers from your notes, PDFs, Word docs, Notion and code, with clickable sources and "I don't know".
- A memory of you and your work, with trust levels, proposals you approve, claims and dated history.
- One memory for every AI tool: Claude Code, Claude Desktop, Cursor, Windsurf, VS Code, Codex (MCP), and any
  OpenAI-style app.
- A research crew (`kbos dispatch`), an AI-written wiki of your projects (`kbos wiki`), a live brain dashboard,
  and evals that run on every change.
- **A guard** (`kbos connect claude-code --guard`) that blocks reading secrets, editing KBOS's engine from another
  project, and one company's folder reaching into another's.
- **One workspace per company** (KBOS Starter clients), each with its own database.

## Coming next (each is built only when its test passes)
People, organisations, meetings and what's owed, as linked records you can ask "who is this?" and "what do I owe them?"; save-now,
process-later capture at session end; a daily summary that rewrites itself; meeting transcripts and email drafts
(never sent). The plan and its gates: [M73](../history/milestones/M73-personal-world/spec.md).

## What KBOS does its own way
- **The database is the truth, not loose files.** Every fact has a source, a trust level and a history, so "who
  said this?" always has an answer. Files are where it comes from and where you can read it.
- **Any AI tool, any model.** Not tied to one assistant; Claude, GPT, Gemini, Kimi, Grok or fully local with Ollama.
- **Companies kept apart.** Separate databases, and a guard that stops one company's work reaching into another's.
- **Proof in numbers.** The trust benchmark ([benchmark.md](benchmark.md)) and `kbos acceptance --compare` measure
  it on your own questions.

## What you'll learn by running it
| Skill | Where KBOS shows it |
|---|---|
| Hooks make the system act; files only inform | the session-start hook (`kbos connect claude-code --hook`) and the guard |
| Code where it's sure, the model where it counts | trust rules, receipts and checks are plain code; the model writes and reasons |
| Context management | `CONTEXT.md` contracts, the context lab ([concepts/context-lab.md](concepts/context-lab.md)) |
| Outputs you can trust | citations, the verifier, rubrics ([concepts/trust-you-can-check.md](concepts/trust-you-can-check.md)) |
| Learning against a loss you can see | [concepts/how-kbos-learns.md](concepts/how-kbos-learns.md) |
| One hub instead of a sprawl of folders | [concepts/second-brain.md](concepts/second-brain.md), [principles.md](principles.md) |

## Get started
The 5-minute path is in [START-HERE.md](START-HERE.md). One tip first: keep KBOS in an ordinary folder, not in
OneDrive or Dropbox, since cloud sync can corrupt the database.
