---
name: kb-meeting
description: "KBOS meeting: meetings and the promises made in them: import, list, mark done, drop, settle names"
argument-hint: "[import <file> | list | done <id> | drop <id> | names]"
allowed-tools: mcp__kbos__owed, mcp__kbos__who, Bash(kbos meeting:*), Bash(kbos owed:*), Bash(kbos contacts:*)
---

KBOS meeting: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** a meeting comes in through `kbos meeting import`; its people and promises are proposals.
Nothing writes a calendar.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `$ARGUMENTS`.

## Process
| The user says | Do |
|---|---|
| "what's on my plate?" / "what do I owe?" | `mcp__kbos__owed` (both ways), soonest due first |
| "log this call" + a transcript file | `kbos meeting import <file> --me "<their name>" [--title ..] [--on YYYY-MM-DD]` |
| "names to review" / "what's waiting?" | `kbos contacts review`: one meeting at a time, count first |
| "yes, Matt is Mathew Sweezey" | `kbos contacts accept <id>`, then `kbos contacts alias "Mathew Sweezey" --alias Matt` so the next meeting links itself |
| "add Jack, he's a designer at X" | `/kb-capture-person`, then accept his proposal |
| "I've done that" | `kbos owed done <id>` |
| "that's not happening" | `kbos owed drop <id>`. Dropped, not done: the honest word |
| "Sam owes me the deck by Friday" | `kbos owed add "<what>" --to Sam --them --due YYYY-MM-DD` |
| "what happened with Sam lately?" | `mcp__kbos__who`: their meetings and what's owed both ways |

A name the user remembers loosely ("the Tuesday call") → ask rather than take the closest match.

## Outputs
- The list or the one-line result, ids kept. For an import: who was proposed and which promises.

## Verify
After done, drop or add, read `mcp__kbos__owed` back and say what it shows.

## Gate (yours)
People and promises from a meeting are proposals: accept or reject only on the user's word. Never sends anything
and never writes a calendar event.
