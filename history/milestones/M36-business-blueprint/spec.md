---
id: M36
title: Business blueprint team — interview, two designs, a critic, decisions and vertical slices
status: review
updated: 2026-10-30
---
# M36 — Business blueprint

## Goal
Your "AI for business system design" chat described a workflow: business problem → blueprint → prototype, learning
the design trade-offs along the way. KBOS already had teams, worker questions (answerable on Telegram), the board and
decision records. This milestone packages that workflow as a team, plus an import that keeps you as the one who
decides.

## What changed
- **`factory/config/teams/business-blueprint.yaml`:** five seats in order.
  - `intake` asks you, three questions at a time, after searching your notes.
  - `problem` writes the problem and workflows, with failure cases.
  - `designs` compares the simplest design with a scalable one and recommends one.
  - `critic` writes ranked findings.
  - `slices` writes the decisions in a fixed shape and three vertical slices, each added to the board.
- **`runtime/blueprint.py`** and **`kbos blueprint import <run-id>`:** `decisions.md` becomes draft decisions (never
  decided ones), and its open questions become unknowns (M35) tied to those drafts. Importing twice adds nothing.
- **`factory/templates/blueprint/`:** the same five documents as templates, with the prompts, for any workspace.

## Done when
- [x] The shipped team runs end to end on the stub and writes all eight files (the `team-business-blueprint` eval).
- [x] The import reads both section styles, makes drafts and unknowns once, and refuses a bad run id or an empty file.
- [x] 55 of 55 evals pass on the stub.
- [ ] Live: one real run on a process of yours (a few cents), then `kbos blueprint import`.

## Not done (on purpose)
- **Recording decisions from inside the team.** No worker tool writes decisions; the import is the human gate.
- **The vocabulary as a hard rule.** Seats are told to use your terms; the documents they read carry the tags.
