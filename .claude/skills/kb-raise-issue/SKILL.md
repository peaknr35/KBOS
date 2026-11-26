---
name: kb-raise-issue
description: "KBOS raise issue: sort a problem with KBOS first, then update, post, or file a GitHub issue on your word"
argument-hint: "<what went wrong, or the idea>"
allowed-tools: Bash(kbos update:*), Bash(kbos doctor:*), Bash(kbos failures:*), Bash(git status:*), Bash(git rev-parse:*), Bash(git ls-files:*), Bash(git remote:*), Bash(gh auth status:*), Bash(gh issue:*)
---

KBOS raise issue: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the report is checked by eye for secrets, similar issues are looked up with `gh issue list`,
and the repository is the one `git remote` names, which the user confirms.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the conversation so far; `kbos update --check`; `gh auth status`.

## Process
1. **Sort it first, from facts.** Four questions, answered from the conversation, never guessed: did the user hit
   it, or did you only notice it reading code · are they stopped right now · is there a way round · is it a
   fault, an idea, or a real need? Take the first row that fits:
   | The situation | What you do |
   |---|---|
   | KBOS is behind (`kbos update --check`) | Say it may already be fixed and recommend `/kb-update`. Never run it for them. |
   | A clash with the user's own tool or setup | Solve it locally first. |
   | Stopped, KBOS current, no way round | The GitHub issue (steps 2 to 4). |
   | They hit it and got round it, or it is an idea | No issue. Draft one short post in their voice and print it; they share it where they choose. One per conversation. |
   | You noticed it in the code; they never hit it | One line saying so, then leave it. |
   "File it anyway" is the user's call: file it, and say in the report that it is not blocking them.
2. **Gather the facts yourself, now, not from memory:** the version (`git rev-parse --short HEAD`); edited KBOS
   files (`git status --porcelain --untracked-files=no`), listed by path or "stock, no local changes"; whether
   each blamed file is KBOS's own (`git ls-files -- <path>`; empty means it is the user's); **run the failing
   thing once more** and keep the exact command and output; the OS and the tool. A check that can't run is named,
   not skipped.
3. **Write it so the team needs no back-and-forth:** first line, what the user was trying to get done. Second,
   what they expected. Then what happened, numbered steps, what was tried, and their own idea of the fix under
   their name. Say which it is: a bug, a limit, a local struggle, their own tool.
4. **Before the yes:** `gh issue list --search "<title words>" --state all` and read out anything close ("is this
   yours?"). Show the whole report and name the repository it will go to. On the yes:
   `gh issue create --repo <owner/name> --title "..." --body-file <file>`. Give the link back.
   Not signed in → the user runs `gh auth login` themselves; that sign-in is theirs.
5. Offer `kbos failures add` to keep it in KBOS's own mistake log too.

## Outputs
- Where it went: an update recommended, a post printed, an issue link, or one line and nothing filed.

## Gate (yours)
Nothing is sent without a yes to that exact report. Read the report for keys, tokens, names, emails and note
contents before showing it, and take them out: there is no automatic scrub here. Never refuse a filing because a
similar issue exists.
