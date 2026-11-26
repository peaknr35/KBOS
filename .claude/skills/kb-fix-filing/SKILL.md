---
name: kb-fix-filing
description: "KBOS fix filing: find files in the wrong place and move each to its home, on your call"
argument-hint: "(no arguments)"
allowed-tools: Bash(python ops/scripts/check_icm.py:*), mcp__kbos__search_knowledge, Read
---

KBOS fix filing: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** no automatic filing, backup before a move or undo command. `check_icm.py` checks the KBOS
folder's own structure only. Moves are done by hand on the user's yes.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `python ops/scripts/check_icm.py` (run in the KBOS folder; it writes nothing).

## Process
1. Run the check. Clean → "Filing's in shape, nothing out of place." Stop.
2. **Look before you move.** Read the head of each flagged file. If its home isn't plain, one
   `mcp__kbos__search_knowledge` for context. Name what it is: a plan, a note, research, a draft, stray code, junk.
3. **Propose the home, one line each** (what it is · where it should go · why), using the "Where things live"
   table in the root `CLAUDE.md`. In this order:
   - **Move** it there (`git mv` for a tracked file).
   - **Keep** it: say why, and name it in that folder's `CONTEXT.md` so the check stops flagging it.
   - **Delete** last, and only on a clear yes for that file. There is no undo here, so offer `_archive/` first.
4. Re-run the check and show the shorter list.

## Outputs
- What moved where, what was kept, what is left. The check's own output as proof.

## Gate (yours)
Nothing moves or goes without the user's pick. Talk plainly and calmly: no rule names, no alarming words. The user
did nothing wrong.
