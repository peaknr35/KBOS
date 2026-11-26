---
id: M71
title: Change guard — tell every AI tool what a change touches before it acts, and the owner what moved after
status: proposed
updated: 2026-11-11
---
# M71 — Change guard (proposed, not built)

> Gate: build only if `hand-test.md` shows briefed tasks break clearly less. Under the freeze: written, not built.
> Decision record: `docs/decisions/0010-truth-and-change-guard.md`. Principles served: P3, P2, P1, P4.

## The loop it closes
act → **change** → break → notice → fix truth. Today a break is found days later. The guard moves sensing to *before*
the change (B1 in the systems map) and reports what moved *after* it (B2).

## What KBOS already has (reuse; don't rebuild)
| Piece | Where |
|---|---|
| What a change touches | `graphify/query.py` `impact()`; MCP `graph_impact`, `find_symbol` |
| Folder rules and the work contract | each `CONTEXT.md` (Invariants, "Work here"); `check_icm.py` |
| Decisions and what would change them | `memory/semantic/decisions.py`; MCP `decide` / `decisions`; `docs/decisions/` |
| Facts that are current vs replaced | `valid_until`, supersession, DISPUTED labels in recall |
| A hook in every harness, before and after the AI acts | `connectors/claude_code.py` (SessionStart, UserPromptSubmit, Stop), `connectors/harness.py` |

## What's new (only if the gate passes)
1. **The brief.** Given the files an AI is about to edit, assemble: the folders' invariants and Skip lists, decisions
   that name those files, the `impact()` result and the tests it names, and any fact about them that's past its
   "still true?" age. Under about 1,500 tokens (P4). One function, used by a hook and an MCP tool (`change_brief`).
2. **When it's delivered.** Claude Code: a `PreToolUse` hook on edit tools, adding the brief once per file per session.
   Other harnesses: the MCP tool, named in their rules block. It informs; it never blocks (blocking is CI's job, E8).
3. **What moved.** After the session (the Stop hook), list the files changed, the tests touched, and any decision whose
   "what would change this" condition the change may have met. It goes to the owner's Today as one line, never into
   memory as a fact (P7).

## Out
- Blocking edits; auto-fixing; letting the guard change decisions or facts (P1).
- Business facts in the first version: code first, because the hand test is on code. Business facts follow only if
  the code version earns its place with a client.

## Verification (when built)
- Unit tests: the brief for a file names its folder's invariants, the decisions that cite it and the tests `impact()`
  finds; it stays under the token cap; the hook adds it once per file per session.
- Plant the bug first: remove the tests from the brief, and a test checking that they're named must go red.
- Repeat the hand test with the automatic brief: the result should match the hand-made one.
