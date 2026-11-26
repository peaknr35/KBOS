---
name: kb-google-accounts
description: "KBOS google accounts: connect, list or remove the Google sign-ins KBOS uses"
argument-hint: "[connect | list | remove <name>]"
allowed-tools: mcp__kbos__connectors, Bash(kbos google-auth:*), Bash(kbos connect:*), Bash(kbos doctor:*)
---

KBOS google accounts: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** two Google sign-ins: `kbos google-auth` (calendar events and files KBOS creates in Drive) and
`kbos connect gmail` (read-only mail).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `mcp__kbos__connectors`; `kbos doctor --quick`.

## Process
1. **Read the state first** (Inputs). Lead with what is already connected.
2. **Calendar and Drive files:** `kbos google-auth`. It opens the browser once. If it says Google isn't set up,
   pass on its message as written; don't guess the console steps.
3. **Gmail, read-only:** `kbos connect gmail --account <label>` (default label `personal`; run again with another
   label for another mailbox). Then `kbos connect sync gmail` for the first read.
4. **Prove it:** `kbos connect test <name>` with the name `kbos connect list` shows. "Connected" means a real read
   worked, not just a sign-in.
5. **Docs, Sheets and Drive:** the `google` connector (a community MCP server, `workspace-mcp`, read-only, every call
   waits for an OK, off by default). The user puts `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` in
   `.env` themselves, then runs `kbos connect on google` and `kbos connect test google`. The first test downloads
   and runs the package and opens the Google sign-in: that is their call, so they run it.
6. **List:** `kbos connect list`. **Remove:** `kbos connect remove <name>`, only on the user's word.

## Outputs
- One line per sign-in: what it covers and whether the test read worked.

## Gate (yours)
The address comes from Google after sign-in; never type it for them. Never ask for a password in the chat. Two
accounts that fit one word → ask, never pick.
