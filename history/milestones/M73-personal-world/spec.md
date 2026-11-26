---
id: M73
title: A personal world — people, meetings and what you owe, plus Glitch's best habits, built KBOS's way
status: built (all seven parts; parts 3–6 ahead of their gates, on the owner's decision)
updated: 2026-11-11
---
# M73 — A personal world (built)

> Gates: each part below has its own. Part 1 (guard hooks) is security hardening and may go first; every other part is a
> feature under the freeze. Serves principles P1 (only the owner changes what's true), P2, P4, P7 and P8.
> Reference: Glitch (`E:\glitch`), studied read-only on 2026-11-11. Its repository has no root license, so **ideas
> only, no code copied**.

## Why
Glitch answers "what do I owe Sam?" with a database lookup, because it holds people, meetings and actions as typed
data. KBOS holds typed *memories* with sources and trust, but no model of the people in your work. The same gap blocks
the five-company owner's likely first question: what's still owed, to whom, across companies.

## One decision, kept on purpose
In Glitch the markdown notes are the truth and the database is rebuilt from them. **KBOS keeps the database as the
truth**: every fact carries its source, trust and history, and only the owner's word replaces it. From Glitch, KBOS
borrows the discipline instead: one dictionary of allowed values, a check before every write, and a proposal for
anything about a real person.

## The parts, in order

### Part 1 — Guard hooks in every AI tool (security; may go first)
- A `PreToolUse` hook (and each harness's equivalent, through `connectors/harness.py`) that **blocks** reads of
  `.env`, keys and token files, and **blocks** writes to KBOS's own engine (`app/src/kbos/`, `factory/config/`)
  from a session that isn't working on KBOS itself. It **warns** before writes outside the working folder.
- **Company isolation:** folders listed in `[guard] isolate` (e.g. a `clients/` folder) have children that can't see each
  other. A session working inside one company's folder is blocked from reading or writing a sibling company's folder.
- One rule file and a thin adapter per tool, so every AI tool runs the same rules. Every block says how to get past it
  on purpose.
- Gate: none beyond tests (it removes risk, adds no feature). Planted bug: delete one rule, and its test goes red.
- **Built (2026-11-11), Claude Code:** `app/src/kbos/guard/`, `kbos connect claude-code --guard` (opt-in, `--remove`),
  30 tests. **Then (2026-11-11), every tool with a blocking hook:** `kbos connect codex|cursor|gemini --guard` (or
  `--all --guard`): the same rules, read from each tool's own event shape (Codex `apply_patch` is checked file by
  file), and the block in each tool's own output; 18 more tests. Windsurf, VS Code and Claude Desktop have no
  blocking hook KBOS writes yet. Cursor reads no output as invalid, so the guard answers `allow` when nothing is
  blocked; Cursor's docs don't say whether that skips Cursor's own approval prompt.
- **The warning (2026-11-11):** a write outside the session's folder asks first in Claude Code (`ask`); temp files
  and the tools' own folders never ask. Codex parses `ask` but doesn't support it, and Gemini CLI has no ask, so
  they get blocks only. **Not doable yet:** Windsurf is now Devin's desktop app, and its hook input isn't
  documented; KBOS won't guess at a format that blocks work. Part 1 is done for every tool with a documented hook.

### Part 2 — The spine: people, organisations, meetings, actions (the big one)
- **One workspace per company, each with its own database** (owner decision, 2026-11-11). Not a `scope` column in one
  shared database: one wrong query there could leak a company's people into another's answer. Each company is a KBOS
  Starter client (its own `data_dir`, settings and port), and the tables live inside it: `person` (+ aliases,
  identifiers), `org`, `meeting` (+ participants), `action` (what's owed, by whom, to whom, due), `interaction`.
- **The only cross-company view** is an owner-only roll-up (`kbos owed --all`): it asks each workspace for its open
  actions (title, counterparty, due) and lists them side by side. It never copies one company's facts into another's
  database, recall or AI context, and an AI tool connected to one company can't call it.
- **Actions reuse commitments.** A commitment memory with `due_on` becomes, or links to, an action: no second to-do list.
- **One dictionary.** All allowed values (statuses, kinds, relations) live in one module; SQL `CHECK`s are generated
  from it, and a test fails on any hand-typed copy (Glitch's best trick).
- **Writes go through one gate.** The owner's own words write directly. Everything else (an email, a calendar invite,
  a transcript, an AI tool) creates a **proposal**: a new person, a changed detail, a possible duplicate. Nothing about a
  real person is created or merged without the owner's yes (P1, P7). Proposals join the existing review queue.
- Gate: the hand test below shows the owner (or the first client) asks people-and-owed questions often enough.
- **Built (2026-11-11), on the owner's decision before the hand test ran:** `app/src/kbos/world/` (`vocab.py` the
  dictionary, `store.py` the gate, `rollup.py` the roll-up), migration `0044_world.sql`, `kbos contacts` (the board
  already owns `kbos people`) and `kbos owed [--all]`, 12 tests including the drift tests and two workspaces with
  the same person's name. The guard also blocks `kbos owed --all` from inside a company's folder.
- **Then:** people proposals join `kbos memory review` (approve or reject them there, or in
  `kbos contacts review`); `kbos contacts log` records contact with a person and `show` gives the last contact; a
  test fails if the MCP server or the API ever imports the roll-up. **Left for later parts:** proposals from email,
  calendar and transcripts (part 6 makes them), and a dashboard view. The hand test still decides part 3.

### Part 3 — Recall that resolves a name and returns a dossier
- `kbos who "<name>"` and MCP `who` / `owed`: resolve the name to one person (or say "ambiguous: which one?" and never
  pick), then gather everything linked: meetings, open actions both ways, last contact, the org, and that person's
  memories, each with its source. Reads only.
- A drift test (Glitch's linkage check): every table linked to a person must be covered by the dossier, or excused.
- Gate: Part 2 built.
- **Built (2026-11-11):** `world/dossier.py`, `kbos who [--json]`, MCP `who` and `owed` (this workspace only),
  the linkage test (reads the live schema; a planted table fails it), each workspace's dossier shows only its own.

### Part 4 — Save now, process later
- A session-end / pre-compact hook only **saves** a redacted transcript excerpt to `data/inbox/sessions/`. A background
  job (sleep, or the next `kbos up`) turns it into memory proposals and a daily-log entry, claiming each file atomically
  so two runs never do it twice.
- Receipts rendered by code from the job record, never by the model, as KBOS already does.
- Gate: the observer hand-off shows today's chat-based capture misses things the owner wanted kept.
- **Built (2026-11-11), before its gate:** `app/src/kbos/inbox/` (`save.py` the hook, `process.py` the claim),
  `kbos connect claude-code --capture` (opt-in, SessionEnd + PreCompact), `kbos inbox [list|process]`, the idle sleep
  loop processes, receipts in `done/`, "Saved sessions" in the daily log. Messages go in with source `session`
  (medium trust), so they are proposals. Claude Code only: other tools' session-end hooks aren't wired.

### Part 5 — A daily "dream" that rewrites the summary
- Once a day, rewrite a short `owner summary` (current focus, open threads, what changed this week) from the last 7
  days, **replacing** stale lines instead of adding. A retired line moves to the daily log, never deleted; a snapshot is
  taken before each rewrite, and an edit whose old text isn't found is held, not written blind.
- This is also where M72's "counters that never fade" get their decay.
- Gate: M72's baseline loss exists, so the rewrite can be shown to help, not just to change things.
- **Built (2026-11-11), before its gate:** `memory/reports/owner_summary.py`, `kbos summary [show|rewrite|fade]`,
  once a day from the idle sleep loop. Written in code, not by a model (so nothing is invented). **Kept behind the
  gate:** `fade_counters` runs only by hand, because changing ranking weights needs M72's baseline first.

### Part 6 — Inbox and call transcripts (read-only first)
- Transcripts: a connector for one call recorder (as Glitch does with Granola), read in a walled-off sub-agent, written
  as a meeting with proposed people and actions.
- Email triage: rules learned from the owner's corrections; drafts only. **Never sends, never books**: the owner presses
  send (same line as Glitch, and already KBOS's rule).
- Gate: a client or the owner names email or calls as where their slowest question lives.
- **Built (2026-11-11), before its gate:** `kbos meeting import <file> [--me NAME]` reads any recorder's export
  (plain, WebVTT, SRT) by rules, and proposes the meeting, its people and the actions said in it. `kbos email triage`
  sorts synced Gmail by rules learned from `kbos email label`; `--propose` proposes important senders;
  `kbos email draft <id> --say` writes a draft file. A test fails if anything in `world/` imports a mail sender or an
  HTTP client. **Differs from the plan:** rules, not a walled-off model, read transcripts (safer: no model sees the
  text); no recorder-specific connector yet; drafts hold your words, KBOS doesn't write the reply for you.

### Part 7 — Workspaces and a command manual
- Workspaces: a project folder registered with KBOS, its own git, a pre-commit secret scan (reusing
  `ops/scripts/scan_secrets.py`), `kbos work-on <name>` to enter it.
- One command manual for agents (`docs/operations/commands.md`), generated from `build_parser()` so it can't drift.
- Gate: none for the manual (it's documentation); workspaces wait for real demand.
- **Built (2026-11-11):** `docs/operations/commands.md` from `ops/scripts/build_commands.py`; a test fails when it drifts.
- **Workspaces built (2026-11-11), before real demand:** `kbos workspace add <name> <folder>` (git init if needed, a
  staged-secret scan as the pre-commit hook, never replacing yours), `kbos work-on <name>` (where it is, git state,
  open threads and promises scoped `project:<name>`). A shell can't be moved by a command, so it prints the `cd`.

## Out
- Flipping KBOS to "notes are the truth".
- Copying any of Glitch's code, prompts or wording.
- Any automatic person creation or merge; any sending or booking.
- Building all parts at once: each part ships alone, with its own tests and evals.

## Verification (per part, when built)
- Part 1: a test per rule, planted bug first; the rules load identically in every harness adapter.
- Part 2: dictionary drift test; isolation (two workspaces with the same person's name: each dossier shows only its own
  facts; the roll-up lists both without merging them; a session in one company's folder is blocked from the other's); an AI-written person
  fact stays a proposal; migration backed up and restore-tested.
- Part 3: ambiguous names return "which one?"; the linkage test fails when a new linked table isn't covered.
- Parts 4–6: atomic claim (two runs, one result); nothing sent or booked; transcripts read as data.
- Every part: `pytest -q`, strict stub evals, `check_icm.py`.
