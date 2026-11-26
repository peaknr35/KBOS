---
name: kb-work-on
description: "KBOS work on: work in a project by naming it"
argument-hint: "<project name> [, a task]"
allowed-tools: Bash(kbos work-on:*), Bash(kbos workspace:*), Bash(git -C:*)
---

KBOS work on: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** no 'active project': `kbos work-on` shows the project and you work in its folder.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the name in `$ARGUMENTS`.

## Process
1. **No name** → say you are back at the KBOS level. There is nothing to clear.
2. **A name** → `kbos work-on <name>`. Say first, in this order: where it is, its git state, its open threads and
   promises. Then one line: which project you're in, that its own repo stays separate from KBOS, and that you
   still use KBOS memory.
3. **Not found** → `kbos workspace list`. One close name → "did you mean X?". Several → name them and ask. None →
   offer `/kb-new-workspace` or `/kb-import-workspace`. Never pick for the user.
4. **A task named in the same breath** ("work on the site, fix the header") → `/kb-task`.

## Outputs
- The project's state, then the one-line announcement.

## Gate (yours)
"Where did we leave off?" is answered from the project itself (its git log and the `work-on` output), not from
memory of an old summary. Commits run with `git -C <folder>` so they land in the project's own repo.
