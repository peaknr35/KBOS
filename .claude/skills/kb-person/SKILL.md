---
name: kb-person
description: "KBOS person: the people in your work: look up, list, add, log, merge, review proposals"
argument-hint: "[name | list | add <name> | review | merge <keep> <merge>]"
allowed-tools: mcp__kbos__who, mcp__kbos__owed, Bash(kbos contacts:*), Bash(kbos who:*)
---

KBOS person: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** a contact has a name, org, role, aliases and emails; contact is logged with `kbos contacts
log`. Note `kbos people` is something else (who may use this KBOS, and their tokens): contacts are `kbos contacts`.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `$ARGUMENTS`.

## Process
| The user says | Do |
|---|---|
| "who is X?" / "is this someone I know?" | `mcp__kbos__who`; two fit → ask which |
| "who do I have?" | `kbos contacts list` |
| "add <name>" | confirm org and role first, then `kbos contacts add "<name>" [--org ..] [--role ..] [--alias ..] [--email ..]` |
| "I spoke to X today" | `kbos contacts log "<name>" "<what happened>" --kind call\|met\|email\|message\|note [--on YYYY-MM-DD]` |
| "she also goes by Caz" | `kbos contacts alias "<name>" --alias Caz` |
| "what needs my confirm?" | `kbos contacts review` |
| "yes" / "no, drop it" | `kbos contacts accept <id>` · `kbos contacts reject <id>` |
| "these two are the same person" | show both first, then `kbos contacts merge "<keep>" "<merge>"` on a yes |

If the list looks empty or thin, say so and offer `kbos email triage --propose` (people from mail, as proposals).

## Outputs
- The person, the list or the one-line result. Name people by name, never by id alone.

## Verify
After add, log, alias or merge: `mcp__kbos__who` and say what it shows.

## Gate (yours)
Never add a person the user didn't ask for. Never merge on a guess: anything unclear is a question. This keeps
the record; it never contacts anyone.
