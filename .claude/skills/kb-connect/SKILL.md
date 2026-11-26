---
name: kb-connect
description: "KBOS connect: plug your own process or source into KBOS: a few facts, one card, one yes"
argument-hint: "<what you want to reach KBOS>"
allowed-tools: mcp__kbos__connectors, Bash(kbos connect:*), Bash(kbos ingest:*), Bash(kbos sync:*), Bash(kbos meeting:*), Bash(kbos plugins:*)
---

KBOS connect: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** three real doors: an MCP server as a connector (`kbos connect add`), files into knowledge
(`kbos ingest`, `kbos sync`), and a worker tool (`app/plugins/`). Nothing acts on arriving mail.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: what the user wants; `mcp__kbos__connectors` for what is already connected.

## Process
1. **Seven facts, and no more.** Skip any the user already gave; check any you can check yourself.
   Outcome · where the source leaves its output · how a new item is told from a seen one · how fast it must
   arrive · other people's data or secrets in it · what one item is · how much, and whether it may only be read.
2. **Read the source for real, with consent:** open the folder or file head, show one real sample. Read only what
   the user pointed at.
3. **Pick the door that exists:**
   - A service with an MCP server → `kbos connect add <name> --url <url>` or `--command <cmd> [--arg ..]
     [--env VAR]`; `--ask-always` when it can change anything; `--sync-resources` to read it into knowledge.
   - Files or a folder → `kbos ingest <path>`; `kbos sync --plan` shows what a sync would import.
   - A call transcript → `kbos meeting import <file>` (see `/kb-transcripts`).
   - A tool for the agents → a folder in `app/plugins/<name>/` (`manifest.json` + `plugin.py`); `kbos plugins`.
4. **One card, then one yes:** what is read, how often (on each sync; nothing is faster), what is kept, what it may
   change, and how to turn it off (`kbos connect off <name>` / `remove <name>`).
5. **On yes, run it, then prove it:** `kbos connect test <name>` and `kbos connect tools <name>`.

## Outputs
- One of five honest endings: connected · connected after the user's own process saves its output locally · can't
  be read here yet · no door for it today · never needed connecting (a workspace or a skill instead).

## Verify
Read the connector back with `mcp__kbos__connectors`. A yes is never assumed to have landed.

## Gate (yours)
Keys go into `.env` by the user's own hand, never through the chat. A change to what is read is a new yes. When a
step hits a wall, name the wall and offer the options; no retry loops and no workarounds.
