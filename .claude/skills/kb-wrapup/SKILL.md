---
name: kb-wrapup
description: "KBOS wrapup: everything still open across your projects, with a choice per line"
argument-hint: "[freeze]"
allowed-tools: mcp__kbos__board, mcp__kbos__questions, mcp__kbos__handoff, Bash(kbos workspace:*), Bash(git -C:*)
---

KBOS wrapup: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the rows are built here from git, so every number is read at the moment it is shown.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos workspace list`; per project `git -C <folder> worktree list`, `status --short`,
  `rev-list --count @{u}..HEAD`, and `rev-list --count main..<branch>` for each worktree.

## Process
1. **Read, change nothing.** Build one numbered row per open thing:
   ```
   1. website · fix-header  4 commits, not yet merged into local main  close / discard / leave
   2. website · main        2 files, not yet committed                 commit / leave
   3. website · main        3 commits, not yet pushed                  push / leave
   4. notes                 clean ✓
   ```
   Under it, one line from KBOS: cards in Doing and Waiting (`mcp__kbos__board`) and what waits on the user
   (`mcp__kbos__questions`). Nothing open anywhere → say so in one line and stop.
2. **The user answers by number:** `close N` · `discard N` · `commit N` · `push N` · `leave N` · `leave it all`.
   A row they don't name is left exactly as it is. There is no "discard all": six dead trials are six numbers.
3. **Act on each:** close and discard → `/kb-close`. Commit → a checkpoint on this machine. Push → show what goes
   where and ask; the yes releases it (unless the project's setting says automatic).
4. **Close with the honest split:** "1 closed · 1 committed · 2 left". Never "done" over rows still open.
5. **`freeze`** → the rows only; take no reply, act on nothing.
6. Offer a note for tomorrow: `mcp__kbos__handoff`, on a yes.

## Outputs
- The rows, then the split of what ran and what was left.

## Gate (yours)
Nothing is closed, pushed or tidied because it appeared on the list. Never carry a count over from earlier in the
conversation. Left open for weeks is fine.
