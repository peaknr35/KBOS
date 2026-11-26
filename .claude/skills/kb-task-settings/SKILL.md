---
name: kb-task-settings
description: "KBOS task settings: how tasks behave on a project: three answers, asked once each"
argument-hint: "[project name]"
allowed-tools: mcp__kbos__recall, mcp__kbos__remember, AskUserQuestion, Bash(kbos workspace:*)
---

KBOS task settings: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** each answer is saved as a KBOS preference for the project. Nothing enforces it: `/kb-task`
and `/kb-close` read it and follow it.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the project; `mcp__kbos__recall` for "task settings <project>" with `scope: "project:<name>"`.

## Process
1. **Which project:** the one named, else ask (`kbos workspace list`). Never guess: a wrong project stores a real
   decision in the wrong place.
2. **Read what is stored.** Show only answers actually given. An unasked question is reported as **unasked**,
   never as its recommended value.
3. **Ask what is unasked, one at a time,** as choices with the recommendation first:
   - When a task closes, push main? → **you approve** (recommended) · automatic
   - A second task while one is open? → **its own worktree** (recommended) · one at a time
   - Offer to commit as you go? → **at natural pauses** (recommended) · only when you ask
4. **Store each answer as given:** `mcp__kbos__remember`, kind `preference`:
   "Task settings for <project>: <question> = <answer>".
5. Said in a sentence, never asked: "<project> lands through pull requests" / "lands on main"; "no task
   worktrees on <project>" / "back on". Store the same way.

## Outputs
- One line per answer stored, naming the old value when one changed.

## Verify
`mcp__kbos__recall` it back (or say it went to review).

## Gate (yours)
A stored answer is never asked again; choosing the recommendation still counts as answering. Never state a setting
from memory of the conversation: read it back.
