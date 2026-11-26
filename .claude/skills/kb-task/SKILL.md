---
name: kb-task
description: "KBOS task: start a piece of work in its own worktree so it can't collide with other work"
argument-hint: "<the task in your words> [on <project>]"
allowed-tools: mcp__kbos__recall, Bash(kbos workspace:*), Bash(kbos work-on:*), Bash(git -C:*)
---

KBOS task: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** a task is plain `git worktree` on the user's yes. For a task an agent should do, use
`/kb-board` instead.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `$ARGUMENTS` = the task words, used exactly as typed. Never reworded, shortened or titled.

## Process
1. **Which project:** a trailing "on <name>" counts only if `kbos workspace list` has that name; otherwise those
   words are part of the task. No project named → ask, listing what is known. Nothing is written yet.
2. **Read the real state:** `kbos work-on <name>`, `git -C <folder> worktree list`, `git -C <folder> status
   --short`, and the project's task settings (`mcp__kbos__recall`).
3. **When it stops:** not a registered project → offer `/kb-new-workspace` or `/kb-import-workspace`. No git on
   purpose → tasks don't apply; just work in the folder. Set to "one at a time" with a task open → name that task
   and the ways out (close it, bin it, change the setting). Never queue silently, never open one anyway.
4. **Offer, no writes:** its own worktree at `<folder>-<short-task-name>` on a branch of the same name
   (recommended when another task is open), or work on main instead. Open tasks are offered in the same breath.
5. **On the yes:** `git -C <folder> worktree add "<folder>-<short-task-name>" -b <short-task-name>`.
6. From then on all work happens inside that worktree path. Read it from `git worktree list`, not from memory.

## Outputs
- The worktree path and branch, and how it ends: `/kb-close` lands or bins it; `/kb-wrapup` shows what is open.

## Gate (yours)
If a git command fails, say what the error was and stop. Never improvise git around it. Words to use: worktree,
commit (on this machine), merge (into local main), push (leaves the machine), bin, pull request.
