---
id: 0010
status: accepted
date: 2026-11-03
---
# 0010 — KBOS Slim Core: non-core subsystems become add-ons, frozen for 90 days

## Context
The revenue-first audit (founder/audit, 2026-11) scored KBOS a 4/10 product on an 8/10 engineering foundation. The
part buyers trust, memory that knows what was true when, cites every fact and admits only what you approve (0 of 25
planted instructions admitted), was buried under a research crew, a council, a board, a loop, a wiki, voice, 71
"brains", a code graph and Context Lab. A technical buyer said they would notice "too much" in five minutes. Five
pre-sale blockers had to pass before any launch spend: document routing (13/13 Harbor questions cited), a complete
cited first answer on a fresh install, strictly local `local` mode, a 9/9 memory probe, and this freeze.

## Decision
- **A default install is KBOS Slim Core**: memory (recall, `as_of`), the review inbox and quarantine, "still true?",
  provenance (`memory why`, claims), knowledge import and cited answers, MCP and `/v1`, export, and the proof tools.
- **Everything else is an add-on, off unless named** in `[features] addons` (`app/src/kbos/features.py` is the list):
  crew, council, board, loop, wiki, voice, brain, graph, contextlab, whatsapp, telegram.
- **Off means absent, not broken**: no API routes (404), no background loops, no MCP tools, no dashboard screens;
  CLI commands are hidden from `--help` and say how to turn the add-on on. Code and tests stay; tests run with every
  add-on on.
- **Frozen until 2027-01-30**: no new features in add-ons. The Day-90 kill/pivot gate decides what happens after.
- **Memory decisions taken with it (M68)**:
  - `MemoryCfg.auto_accept` defaults to False: with no settings file, what is picked up from chat waits for review.
  - The template keeps `trust_level = "review"`, the level the trust benchmark is reported at (ADR 0009).
  - An unexplained new value from you is still DISPUTED (never guessed). A stated change ("moved", "now", "joined")
    or a clean like/dislike flip closes the old fact.
  - An instruction to reveal a secret is quarantined (status `quarantined`): visible in the review inbox, never
    recalled, never approvable.

## Consequences
- The README and START-HERE describe the core only; add-on concept docs carry a banner and stay linked.
- A user upgrading keeps their data, but add-ons they used disappear until named in `[features] addons`
  (CHANGELOG says so). `"all"` restores the previous behaviour.
- The license changed to proprietary in the same release (LICENSE). Copies received earlier under MIT keep that license.
