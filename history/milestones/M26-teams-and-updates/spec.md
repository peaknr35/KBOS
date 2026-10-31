---
id: M26
title: Teams, mission control and safe updates
status: review
updated: 2026-10-29
---
# M26 — Teams, mission control and safe updates

## Goal
Give KBOS the swarm and update concepts from two outside sources. These are concepts only; nothing is copied.
- **From an agent-swarm guide:**
  - named specialist workers in parallel, each with its own job and model;
  - a status board and an inbox;
  - mission templates, scheduled runs, and files delivered to a folder.
- **From a desktop agent pack:** a version, a changelog, a one-step update that protects the user's data, and an
  update playbook for AI agents.

KBOS already had most of the swarm machinery: the director and crew, the Workers lanes, specialists, personas with
models, the verifier and repair loop, and provider fallback. M26 adds what was missing.

## What changed
1. **Team templates** (`runtime/teams.py`; `factory/config/teams/*.yaml` and yours in `data/teams/`).
   - **What a team is:** a mission with `{vars}`, plus seats. Each seat has a role, an `@specialist`, a model
     (`cheap` | `default` | `provider/model`), an `after:` order and `outputs:` (the files it owes).
   - **Launching:** renders an approved spec whose crew is the seats, so the director is skipped. It passes
     `crew_meta` and the team cap to `create_run` and `plan_tasks`.
   - **Ways in:** `kbos team list|show|run|new|schedule`, MCP `team_run`, and `/api/teams`. Three teams ship:
     `seo-team`, `content-repurpose` and `weekly-report`.
   - **Crew size:** a team may run up to `[teams] max_workers` (8), while a one-off run keeps `[runtime] max_workers`
     (4). The spec crew ceiling went from 6 to 12.
2. **Seat models and the router line.**
   - `execute_task` applies a seat's model above the role, run and persona choices, and still under fallback.
   - Each task stores `routed` (migration 0017), e.g. "researcher @growth-marketer · anthropic/claude-haiku (seat
     model) ← fallback from gemini".
3. **Deliverable files.**
   - The `write_output` tool writes into `data/runs/<id>/files/`, the same jail as the action tools. A seat that owes
     files gets the tool and an instruction to use it.
   - **When files are missing:** the seat is sent back once. If they're still missing, the verifier can't pass the
     run: it holds the report for you (`missing_output`), and there's no rewrite loop.
   - **API:** `/api/runs/{id}/files`, `/files/{path}` and `/files.zip`. The Research run view has a Files gallery.
   - `kbos runs --archive <id>` writes a dated zip.
4. **Scheduled teams.**
   - Schedules live in `data/teams/schedules.json`, set with `kbos team schedule <key> "mon 08:00"` or the Agents
     screen. `team_loop` runs in the `kbos up` lifespan.
   - **One fire per slot:** `last_run` is saved before the launch, and a new schedule never fires at once.
   - **Skips:** under the daily budget cap, or while the team's last run is still going. Each skip leaves an
     activity event.
   - `kbos doctor` lists schedules and warns when there's no daily cap.
5. **Mission control** on the Workers screen:
   - a roster of agents (working, ready, blocked, reviewing, queued; click one to filter);
   - an Inbox (`/api/inbox`: tool approvals, questions, spec approvals, held reports, council boards, board cards
     waiting on you), each with its buttons;
   - the router line and the owed files on each card.
6. **Updates.**
   - `VERSION` is date-based, and `__version__` reads it. `CHANGELOG.md` is newest first. `UPDATE-WITH-AI.md` is the
     playbook for AI agents.
   - `kbos update [--check] [--from folder|zip] [--yes] [--rollback] [--no-build]` (`cli/update.py`):
     1. compare versions;
     2. back up into `data/updates/<stamp>/` (changed files, a patch of your edits, a git tag, a `VACUUM INTO`
        database copy);
     3. apply, never touching PRESERVE (`data/`, every `.env*` except `.env.example`, `settings.toml`, `KB OS/`,
        `references-private/`, `.venv/`, `node_modules/`);
     4. reinstall and rebuild what changed;
     5. run `kbos doctor`.
   - **Rollback** restores the code, and the database copy only after you confirm.
   - **Dashboard:** `/api/version` (the update check is off unless `[updates] check = true`), and `/api/changelog` with
     `/seen` for the What's new card on Today.

## Done when
- [x] A team renders seats with specialist, seat model and files, and runs end to end on the stub, delivering its
  files with router lines.
- [x] A seat that skips its files is sent back once, then held for the owner.
- [x] Schedules fire once per slot, never twice and never at once, and skip under the cap or while busy.
- [x] Updates from a folder and from a .zip never touch `.env`, `data/` or `settings.toml`; the database is copied;
  rollback works; `--check` changes nothing.
- [x] Evals `team-seat-model` and `team-outputs-required` pass. The strict stub eval passes 28/28.
- [x] A live `seo-team` run on the owner's install: 7 files, Haiku seats + Sonnet review, about $1.14. The first
  try found three bugs, all fixed:
  - a reclaimed task's stale copy kept running;
  - seats ran out of steps before writing their files;
  - the missing-file retry fired with no budget left.

## Not done (on purpose)
- **No tmux/terminal panes per agent.** KBOS's live turn-loop timeline already shows every step.
- **No auto-publishing of deliverables.** Files are drafts for a person to publish.
- **The update check makes no network call unless `[updates] check = true`.**
