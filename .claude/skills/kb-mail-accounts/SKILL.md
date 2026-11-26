---
name: kb-mail-accounts
description: "KBOS mail accounts: connect or list mailboxes that are not Gmail or Outlook"
argument-hint: "[connect | list | remove <name>]"
allowed-tools: mcp__kbos__connectors, Bash(kbos plugins:*), Bash(kbos connect:*)
---

KBOS mail accounts: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** any IMAP mailbox connector, its calendar, signatures, per-mailbox settings, reconnect and folder roles.
KBOS reads mail from Gmail only (`kbos connect gmail`, or the `gmail` plugin with `GMAIL_ADDRESS` and
`GMAIL_APP_PASSWORD` in `.env`). Another host works only through an MCP mail server added with `kbos connect add`.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos plugins`; `kbos connect list`.

## Process
1. **List first:** what mail KBOS can already reach.
2. **A Gmail address** → `/kb-google-accounts`. **Outlook** → `/kb-microsoft-accounts`.
3. **Any other host:** say plainly KBOS has no built-in door for it. If the user has an MCP mail server for that
   host: `kbos connect add <name> --command <cmd> [--arg ..] --env <VAR> --ask-always`, then
   `kbos connect test <name>`. If they don't, stop there; don't promise one.
4. **The password:** the user puts it in `.env` themselves. Stop them if they start typing it in the chat. Never
   read `.env` back.
5. **Remove:** `kbos connect remove <name>` on the user's word. The mailbox at the host is untouched.

## Outputs
- The mailboxes KBOS can reach, and for a new one whether the test read worked.

## Gate (yours)
KBOS only drafts; it never sends. Two mailboxes that fit one word → ask, never pick.
