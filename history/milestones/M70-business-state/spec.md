---
id: M70
title: Business state — blockers that are already done, a capped brain dump, big facts checked before big advice
status: proposed
updated: 2026-11-10
---
# M70 — Business state (proposed, not built)

> Gate: build only after the first outside pilot (the four-company owner). No code until then. Written 2026-11-10.

## Context
The owner reviewed a solo-business Obsidian vault for Claude Code (business-vault-os, a reference with no license:
ideas only, no text copied). About 80% of it already exists in KBOS in a stronger, enforced form. Three ideas fill
real gaps. Each one stops KBOS from giving advice that looks fine and is quietly wrong: the same rule as a stage
boundary ("put a check wherever something can go wrong quietly").

Owner decision (2026-11-10): save as a spec for after the pilot. It's not a freeze exception.

## Already in KBOS (don't rebuild)
| Vault idea | KBOS today |
|---|---|
| "Initialize": load context, show state, pick one priority | session-start hook (`kbos context --for-hook`), `kbos today` / MCP `today` |
| Context tiers 0–3 set by hand | retrieval, `client:` / `project:` scopes, folder-scoped briefings (`session_brief.belongs_elsewhere`) |
| "End session" summary and saved task state | `kbos handoff`, M68 receipts and capsules |
| Freshness check on stale advice | `valid_from` / `valid_until`, "Still true?" (`metamemory/confirm.py`, `[memory] confirm_after_days`) |
| Tasks, blockers, critical path | the board: `depends_on`, `blocked_by()`, cards can't move while blocked (`board/__init__.py`) |
| Decisions in project files | decision records with assumptions, flips-if, review date and outcome (`memory/semantic/decisions.py`) |
| "Truth first" instruction | citations on every claim, "I don't know", only the owner's word replaces a kept fact |

## What's new (three pieces, each small)

### 1. Blockers that are already done
**Gap:** the board knows a card is blocked by an open card. It doesn't notice when the blocking work was finished
somewhere else (a memory says "the contract is signed", a run finished, a decision got an outcome) while the card
still says it's open. The briefing then surfaces a blocker that no longer exists.

**Build:** before `today` lists a blocked card, check each open dependency for evidence that it's done: a newer kept
memory or decision outcome about the same subject, or a finished run linked to it. If found, the briefing says
"may already be done: <evidence>, mark done?". It **never moves the card itself**: the owner confirms
(`kbos board move <id> done`). It reuses retrieval and the subject match the memory store already uses for rivals.

### 2. A brain-dump inbox with a cap
**Gap:** quick captures (`("user", "capture")`) land as memories or notes with no routing step, so loose thoughts
pile up next to kept facts.

**Build:** `kbos dump "<text>"` (and MCP `dump`) puts an item in an inbox, kept apart from memory. The weekly review
routes each item to one of four places: a board card, a decision, a memory (owner-approved as usual), or the bin.
Over 20 items unrouted, or any item older than 14 days, the briefing says "process your brain dump" at the top.
Routing proposes; the owner picks. No new trust path: an item becomes a memory only through the normal remember.

### 3. Big facts checked before big advice
**Gap:** "Still true?" asks about facts unconfirmed for 180 days. That's too slow for the few facts every big
recommendation rests on: budget, stage, hours a week, team size, and the one goal.

**Build:** mark a handful of facts as **constraints** (a `kind` or a pinned label, per scope). Each gets a short
confirm window (default 30 days). When an answer, a council verdict or a team plan would recommend spending money or
time against a constraint older than its window, it says so first: "This assumes a $0 budget (confirmed 41 days
ago). Still true?". It never blocks the answer; it states the assumption and its age.

## Out (now)
- Hand-set context tiers per file, and token-budget meters: retrieval and scopes already decide what loads.
- Obsidian-specific frontmatter graphs (`depends_on` in every note): the board and decisions hold those relations.
- Session-length reminders (90 minutes, 2 hours): not KBOS's job.
- Copying any of the reference's text or templates: it has no license.

## Why after the pilot
Demo Day is three weeks out, and none of this helps the pilot's one job (his slowest question, answered across
companies with sources). The pilot also tells us which of the three he'd actually feel. If he never names a stale
blocker or a wrong assumption, cut that piece.

## Verification (when built)
- Unit tests:
  - a blocked card whose dependency has a newer "it's done" memory is flagged, and not moved;
  - the brain-dump cap and the 14-day age show in the briefing;
  - routing a dump item to memory goes through `remember` with the same trust;
  - a recommendation against a stale constraint states the assumption and its age.
- Each check plants its bug first (Session 7's rule): remove the evidence lookup, and the stale-blocker test must go red.
- `pytest -q`, `ruff check app/src`, `python ops/scripts/check_icm.py`, strict stub evals.
