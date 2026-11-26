---
name: kb-workspace-git
description: "KBOS workspace git: back up a project to its own private GitHub repo, push it, share it, and check it really went"
argument-hint: "[back up | push | check | share] <project>"
allowed-tools: Bash(kbos workspace:*), Bash(kbos work-on:*), Bash(kbos secure:*), Bash(git -C:*), Bash(gh auth status:*), Bash(gh repo:*), Bash(gh api:*)
---

KBOS workspace git: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** `kbos workspace add` puts a secret scan in front of each **commit** in that project. Nothing
in KBOS reads a push from another tool or scans the history already there. The rest is plain `git` and `gh`, one step
at a time.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos workspace list`; per project `git -C <folder> remote -v` and `status --short`; `gh auth status`.

## Process
1. **The picture first, in three short sentences, no git words:** which projects have no copy off this machine,
   what a private home online gives them (safe if the machine dies; share one project without showing the rest),
   and the ask. The GitHub sign-in is once for the machine, not per project.
2. **Expect a steer, not just a yes** ("this one stays local", "can't they all go in one place?"). One repo is one
   door: everyone let in sees everything in it. One per project means the user chooses who sees which.
3. **Not signed in** → the user runs `gh auth login` themselves; walk each question as it comes.
4. **Connect, in the safe order:**
   - **What stays off the internet?** Ask. Add those paths to `.gitignore` before anything leaves. If a path is
     already in the git history, say it plainly: past versions go up with the push, and ignoring it now can't
     unpublish its past. Rewriting history is the user's to do in their own terminal, never done here.
   - **Check for secrets:** `kbos secure audit <folder>` and read it out. It checks the files, not the history;
     say so.
   - **Preview:** the repo name, private, how many files, what stays here. Then the yes.
   - `gh repo create <name> --private --source <folder> --push`.
5. **Prove it, one line per check:** reachable (`gh repo view`), the online copy matches
   (`git -C <folder> rev-parse HEAD` equals `rev-parse @{u}`), and private (`gh repo view --json visibility`).
   Say "private and verified" only when that read came back private.
6. **Day 2, "push <project>":** show what is going up (`git -C <folder> log @{u}..HEAD --oneline`), their word,
   `git -C <folder> push`, then the head check again. If the online copy has newer work, nothing went up: bring it
   down first, never force.
7. **Share:** `gh api -X PUT repos/<owner>/<repo>/collaborators/<user> -f permission=pull|push` on a yes. Say who,
   which role, and that they get an invitation to accept.
8. **A key in the way:** nothing went online. Take the key out of the file with the user (usually into `.env`),
   and tell them to cancel the key where they got it.

## Outputs
- What was done, what it means, and how it runs from now on: "work on <project>" when starting, "push <project>"
  when they want new work up.

## Gate (yours)
Nothing leaves the machine without a yes: create, push and share each preview first. The KBOS folder itself is
never pushed by this command; its `data/` and vault are private. Never rotate a credential, delete a remote,
force-push or rewrite history. Verified means the online copy matches what is committed; files never committed
are not part of that claim.
