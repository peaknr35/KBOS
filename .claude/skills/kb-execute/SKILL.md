---
name: kb-execute
description: "KBOS execute: build from a plan, one checked and committed checkpoint at a time"
argument-hint: "<spec id or plan file>"
allowed-tools: mcp__kbos__board, mcp__kbos__recall, Read, Grep, Glob, Edit, Write, Bash(kbos spec:*), Bash(kbos review:*), Bash(kbos work-on:*), Bash(git -C:*)
---

KBOS execute: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the plan is a spec (`kbos spec show <id>`), agents can take its tasks from the board (`kbos
spec board <id>`), and `kbos review` reviews the diff.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the plan (`kbos spec show <id>`, or the file named); where this session is (`kbos work-on <project>`,
  `git -C <folder> worktree list`).

## Process
1. **Where am I?** Say it in one line: the project, a task worktree or not. The plan was made for one place; if
   this session is somewhere else, stop and ask before anything is built. Never build into the wrong task.
2. **Read the whole plan.** Check it first: a step that edits KBOS's own files from another project, or turns a
   guard off, is the plan being wrong. Stop and send it back to `/kb-plan`; never work around it.
3. **How it runs** (from the plan's answer; ask once if missing):
   - **Agents:** `kbos spec board <id> --agent <name>` puts the tasks on the board; watch with `/kb-board` and
     `/kb-jobs`. Check every result against the real files, never against the agent's report.
   - **Here:** this conversation builds it, task by task, in order. `kbos spec next <id>` names the next one.
4. **The lay of the land, then start:** one row per checkpoint and when it runs (now, alongside, after), where
   commits land, and that the push comes once at the end on a yes. The command was the go; don't ask again.
5. **Per checkpoint:** build → run its proving commands → fix until they pass → commit it and say where it landed
   ("committed to local main" or "committed on the task's branch") → note the result and evidence in the plan.
   Three beats to the user, silence between: what this is · what they will see · checked, and what is not done yet.
6. **Something new turned up** → one line, write it into the plan first, then build it. Never a silent extra.
   Changes in the folder this build didn't make are shown, never swept into a commit.
7. **Tests and checks:** every test the plan names, then every validation command, in order. Then
   `kbos review` on the result. Anything with a screen is opened and used for real, and shown early.
8. **Long build:** when this conversation is about half full, finish and commit the checkpoint, note which is next
   in the plan, and give the line to paste in a fresh one: `/kb-execute <id>`.

## Outputs
- Tasks done, files created and changed, tests added and their results, the output of each validation command.

## Verify
All tasks done, all tests and validation commands pass, the project's own conventions kept.

## Gate (yours)
The delivery gets its own last message: "Everything is built, tested and committed. Push it now?" (in a task
worktree: "Close the task now?" → `/kb-close`). A no is a finished place to stop. A user's "push" at any time wins.
Never push or merge by another road.
