---
id: M66
title: Proving KBOS learns — scoped exceptions, the learning bake-off, memory that arrives on its own, standing questions, a KBOS row
status: review
updated: 2026-11-01
---
# M66 — Proving KBOS learns

## Goal
The owner shared a documentation-based evaluation, "second brains that learn", of seven tools (Cortex, Obsidian,
Notion, Taskade, Hindsight, Mem0, Letta). It proposes tests for consolidation, contradiction vs a scoped exception,
behaviour change after a reset, an inspectable path, zero-prompt adaptation and forgetting. KBOS already passed most
of them. Two real gaps came out of checking them against the code:
- **Scoped exceptions:** "use cloud hosting for this demo" was read as a global preference.
- **Memory that arrives on its own:** AI tools only got memory when they called MCP `recall`.

The owner chose all of it, plus claims that keep their exceptions and per-project standing questions. The
session-start hook and standing questions are explicit exceptions to the M65 feature freeze, by the owner's choice.

## Deliverables
- **Scoped exceptions** (`memory/metamemory/admission.py`, `memory/semantic/store.py`):
  - "for the Harbor project / only for Acme / for the Northwind account" scopes a fact or preference to
    `project:` / `client:` (matched to an existing spelling, case-insensitively);
  - "just this once / for this demo / in this case" keeps an exception note with no slot (`subject = exception`);
  - "from now on / going forward" still replaces the global value;
  - an exception is never a rival (`_admit`, `_maybe_rival`, `_find_rival`);
  - recall labels it `[kind, exception]`.
- **Preference topics** (`admission.slot`, `store._clashes`): "I prefer tabs for indentation" is about
  indentation, not tabs, so "from now on I prefer spaces for indentation" replaces it. Found by the bake-off.
  Without a stated change, a different choice for the same topic goes to the "may contradict, ask you" net
  (`_maybe_rival`) rather than a hard clash, so several "I prefer X for chores" lines can still live side by side.
- **Claims keep their exceptions** (`memory/semantic/claims.py`, migration `0041_claim_exceptions_standing.sql`):
  - exception and scoped memories are split off a cluster before `lexical_conflicts` / `_gate`;
  - they are stored in `claims.exceptions` and in each release's manifest;
  - recall shows "· exception (project:Harbor): …";
  - `forget_memory` strips a purged id from claims and releases.
- **Standing questions** (`memory/semantic/standing.py`, the same migration):
  - `add`, `propose_refresh`, `approve`, `check`;
  - sleep proposes a refresh when an answer's sources change or gain new ones, shown as an insight;
  - the approved answer never changes without you;
  - surfaces: `kbos standing`, `/api/standing`, MCP `standing_answers` (read-only);
  - purge clears any answer a memory backed, and `privacy_erase` covers the table.
- **Memory that arrives on its own** (`session_brief.py`, `folder_project.py`):
  - `kbos context [--for-hook]` prints the brief for the folder an AI tool starts in: the project's memories and
    standing answers, top preferences, promises due, open threads, still-true items;
  - every line names its source, and nothing from another scope is included;
  - wrapped in `<evidence source="kbos-session-start">`;
  - SQLite and tomllib only, with `python -m kbos context` skipping the CLI; silent on any error.
  - `kbos connect claude-code --hook` shows the settings change and writes it after a yes; `--remove` undoes it.
- **The learning bake-off** (`quality/evals/cases/learning-bakeoff-*.yaml`): consolidation with exceptions, a
  correction after a reset (memory on vs off), cross-scope intrusion, a verified purge (residual count 0), and four
  conflict types. The runner's `memory` step gained `claim_sources`, `claim_exceptions`, `conflicts`, `residual`,
  `excluded_scope`, `disputed` and `brief_cwd`.
- **The trust benchmark** gained a fifth kind, `exception`: 12 cases (8 dev, 4 held out), written before the fix.
- **`docs/comparison.md`**: the owner's ten-dimension matrix plus a KBOS row where each cell names its evidence, and
  where KBOS is weaker.

## Results (measured 2026-11-01, stub provider, no model)
- Trust benchmark, `exception` kind: **before** the fix 2/4 held out, 6/8 dev; **after**, 4/4 and 8/8. Overall held
  out went from 27/36 (75%) to 29/36 (81%), and dev from 68/76 to 70/76. The other kinds didn't change.
- Learning bake-off: 5/5. The first run found two real gaps, both fixed: the preference-topic slot, and a one-off
  exception just under the clustering bar. **Honest note:** the exception-attachment bar (`EXCEPTION_LINK = 0.25`)
  was set while looking at that bake-off case. It is a bake-off case, not a held-out one.
- The brief: about 0.2 s per session start on the owner's machine (about 0.09 s of that is Python starting). The plan
  aimed for 0.15 s; the full CLI took 0.63 s.

## Not adopted
- Strengthening links because memories were retrieved together: KBOS strengthens only after a verified good outcome.
- Promoting nightly summaries to rules without review: consolidation proposes; you approve.

## Checks
`pytest -q`, `kbos eval run --provider stub --strict`, `kbos trustbench --split heldout --min 0.75`,
`python ops/scripts/check_icm.py`.
