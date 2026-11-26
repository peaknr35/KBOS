---
name: kb-workspaces
description: "KBOS workspaces: list the project folders KBOS knows"
argument-hint: "(no arguments)"
allowed-tools: Bash(kbos workspace:*), Bash(kbos work-on:*)
---

KBOS workspaces: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** a workspace is a name and a folder (`kbos workspace list`).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos workspace list`.

## Process
1. `kbos workspace list`. For each project: its name, where it is, git-backed or not.
2. None yet → say so and offer `/kb-new-workspace` or `/kb-import-workspace`.
3. One health line under the list, only if something is off (a folder that is gone): "run `/kb-fix-workspaces`".

## Outputs
- A short plain list. No flags, no JSON.

## Gate (yours)
Read-only. This never creates, changes or removes a workspace.
