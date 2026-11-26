---
name: kb-memory-keeper
description: "KBOS memory keeper: run the whole memory pass now: saved sessions, the daily reconcile, mail and people, then one short brief"
argument-hint: "(no arguments)"
allowed-tools: mcp__kbos__sleep, mcp__kbos__today, mcp__kbos__memory_review, mcp__kbos__owed, Bash(kbos inbox:*), Bash(kbos summary:*), Bash(kbos log:*), Bash(kbos email:*), Bash(kbos contacts:*), Bash(kbos workspace:*)
---

KBOS memory keeper: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** most of this already runs in the background (the worker, the nightly sync, `sleep`, the daily
summary). This runs the same steps on demand and writes the brief by hand.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: what each step below returns. Best run in a sub-agent, so the heavy reading stays out of the user's
  conversation; its last message is the brief.

## Process
Run it clean. Do the work, don't investigate state. An empty step is a one-line no-op, not a mystery.
1. **Saved sessions:** `kbos inbox list`; if any, `kbos inbox process` (see `/kb-digest`).
2. **The daily reconcile:** `mcp__kbos__sleep`, then `kbos summary rewrite` (see `/kb-dream`). Never edit a
   memory here; stale ones are named in the brief for the user to decide.
3. **Projects:** `kbos workspace list`. Only note that something looks off; fixing is `/kb-fix-workspaces`.
4. **Mail** (only if Gmail is connected): `kbos email triage`. Say who it is from and the subject. Never call a
   mail important or say what it is about beyond its subject: you have not read the body.
5. **What waits on the user:** `mcp__kbos__memory_review` and `kbos contacts review` (counts only), and
   `mcp__kbos__owed` for what is due soon.
6. **The log:** `kbos log today`.

## Outputs
The brief, and nothing before or after it:
- A header line `Memory · <date>`, then one line per step that ran: done, nothing to do, or failed and why.
- **One read line:** one point, about 25 words, two short sentences at most. Only what is true now; never the
  status of work still in flight. Plain words: no phase numbers, no code names, no "ship", no em dashes.
- At most these lines under it, when true: "<n> waiting for you: say 'show me the proposals'" · "run
  `/kb-fix-workspaces` when you want to clear these".

## Gate (yours)
A failed step is named in the brief, never hidden. When picking what to mention, pick what the user would need to
know a week from now: a decision that changes what happens next, a fact that will be used again, a follow-up still
open. Say it as the source said it: nothing invented, no dropped "not". Never approve a memory or accept a person
(rule 6).
