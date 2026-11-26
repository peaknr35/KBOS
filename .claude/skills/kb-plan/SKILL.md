---
name: kb-plan
description: "KBOS plan: turn a feature request into a plan another agent can build in one pass (no code is written here)"
argument-hint: "<the feature or task>"
allowed-tools: mcp__kbos__spec_start, mcp__kbos__recall, mcp__kbos__search_knowledge, mcp__kbos__find_symbol, Read, Grep, Glob, WebFetch, Bash(kbos spec:*), Bash(kbos workspace:*), Bash(kbos work-on:*)
---

KBOS plan: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the plan store is `kbos spec` (MCP `spec_start`): it writes `data/specs/<id>/` with a
constitution, a spec, a plan and a task list with dependencies. This skill adds the codebase reading and the questions
around it.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `$ARGUMENTS` (empty → ask which feature; there is no queue). The project it is for.

## Process
1. **One stop, all the questions,** answered in one line: **where** it is built (the project the user is in, another
   by name, a new one, or the KBOS folder itself: a plugin in `app/plugins/` or a skill) · **how** it is built
   (agents on the board, or this conversation builds it) · **stress-test the plan?** yes or no. Skip any the ask
   already answers. Never list every workspace; take a name. In a task worktree (`/kb-task`) ask one thing instead:
   is this part of that task, or separate?
2. **Understand it:** the problem, who it is for, the kind (new, change, refactor, fix), how big. Write the user
   story: As a ... I want ... so that ...
3. **Read the codebase:** structure, similar code to mirror (with file and line), naming and error-handling habits,
   the test setup, the files that must change and the new ones. In the KBOS folder, follow
   `factory/playbooks/implement-feature.md` and the folder's `CONTEXT.md`. Unclear requirement → ask now.
4. **Research outside:** official docs with section links, known gotchas, version notes.
5. **Read big sources in full,** then check each source was used. One line to the user only if they were large.
6. **Write the plan:** `mcp__kbos__spec_start` with the idea and project (`finish: false` to stop after the
   constitution so the user can edit it). Then put what you found into the plan and task files it made: files to
   read first, patterns to follow, each task as ACTION + file + what to do + a command that proves it.
   - Cut tasks on **file boundaries**: one owner per file, so tasks can run side by side.
   - Mark each task **independent**, or say in one line why it must wait.
   - Group into **checkpoints**: each one useful, checkable and committable on its own.
   - Tests: a sweep for every "never / always" rule, the first-ever run beside the repeat run, every surprising
     status, and both sides of anything that claims to copy other logic.
7. **Check your own plan before handing off:** no step edits KBOS's own files from another project, no step turns
   a guard off, every task has a command that proves it.
8. **Stress-test (if they said yes):** a fresh sub-agent reads the plan file and returns findings only: does it
   serve the why, is it complete, is it safe, can it be built first pass. Fold the findings into the plan file.

## Outputs
- A summary, the spec id and folder, the risks, a confidence score out of 10, then the close:
  "Your plan's ready: `/kb-execute <spec id>`".

## Gate (yours)
No code in this phase. Small neat blocks, plain words, depth when asked. The plan must pass the no-prior-knowledge
test: someone new to the code could build from it alone.
