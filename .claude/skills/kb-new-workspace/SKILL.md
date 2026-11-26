---
name: kb-new-workspace
description: "KBOS new workspace: register a new project folder with KBOS"
argument-hint: "[rough name or what it's for]"
allowed-tools: Bash(kbos workspace:*), Bash(kbos work-on:*)
---

KBOS new workspace: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the folder lives where the user says, not inside KBOS. `kbos workspace add` registers it,
runs `git init` if needed and adds the pre-commit secret scan.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `$ARGUMENTS` (a name or a phrase, both optional).

## Process
1. **Ask only what is missing,** my recommendation first:
   - **Name:** a clean lowercase-hyphen name is used as given; otherwise propose one and confirm. The naming rule
     is mine to apply, never the user's to remember.
   - **Folder:** where it should live. Offer to create it if it isn't there.
   - **Git or not** (always ask): code and writing keep git history; an asset library (images, video, brand
     files) skips git: ask where it is backed up and say that back.
2. **Show the plan, no writes:** "a project called <name> at <folder>, git-backed, secrets checked before each
   commit. Good to go?"
3. On the yes: `kbos workspace add <name> <folder> [--no-git]`.

## Outputs
- "<name> is registered at <folder>", git or not, and the next step: `/kb-work-on <name>`.

## Verify
`kbos workspace list` shows it. If the command failed, say so plainly; don't report it as done.
