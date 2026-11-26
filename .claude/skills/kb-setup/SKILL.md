---
name: kb-setup
description: "KBOS setup: first-run setup: settings, keys, database, then a health check"
argument-hint: "(no arguments)"
allowed-tools: Bash(kbos doctor:*), Bash(kbos install:*), Read
---

KBOS setup: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** `kbos install` owns its own questions and asks them in the terminal, so the user runs it; the
agent guide is `INSTALL_FOR_AGENTS.md`.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `INSTALL_FOR_AGENTS.md` in the KBOS folder; `kbos doctor`.

## Process
1. **Ask first:** "Do you already have KBOS somewhere else, on this machine or another?" Yes → stop and go to
   `/kb-bootstrap`. Nothing has been written, so nothing is wasted.
2. **A safe place:** if the folder sits in OneDrive, iCloud or Dropbox, warn once (a synced database can corrupt)
   and offer to help move it. It is a warning; carry on if they decline.
3. **Install:** follow `INSTALL_FOR_AGENTS.md`. The interview is the user's: they run `kbos install` in their own
   terminal (or you run `kbos install -y` for the defaults, on their yes). Keys go into `.env` by their hand.
4. **Check:** `kbos doctor`. Read each failing line out in plain words with the fix it names. One at a time.
5. **Next doors:** `/kb-google-accounts`, `/kb-connect`, `kbos connect claude-code --hook`.

## Outputs
- What is set up, what failed and the one thing to try for each.

## Gate (yours)
Never ask for a key in the chat or print `.env`. Never paper over a failed step. Safe to run again: it only fills
what is missing. The user starts KBOS themselves (rule 1).
