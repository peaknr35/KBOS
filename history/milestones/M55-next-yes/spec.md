---
id: M55
title: Next yes, a proof folder and a setup interview
status: review
updated: 2026-10-31
---
# M55 — Next yes, a proof folder and a setup interview

## Goal
Every new KBOS install gets a `data/next-yes/` folder where the owner keeps what they can honestly say about their
work, each claim labeled by how they know it and who may see it, and a playbook their assistant follows to turn it
into a pitch, offer or proposal for one named person. Based on the owner's own hand-built next-yes skill.

## Deliverables
- `factory/templates/next-yes/`: the folder an install copies (CONTEXT router, me, work and opportunity templates,
  evidence log, people).
- `factory/playbooks/next-yes.md`: three jobs (fill the folder, pitch one person, list the gaps) and the honesty rules.
- `kbos install` creates `data/next-yes/` from the template only when it doesn't exist yet: an existing folder is
  never touched.
- `paths.NEXT_YES_TEMPLATE`, `Settings.next_yes_dir`.
- `kbos pitch "<who>" [--kind customer|funder|boss|users] [--ask] [--opportunity] [--may-name] [--check]`
  (`app/src/kbos/pitch.py`): only PUBLIC / NO NAMES claims (ASK FIRST with `--may-name`), never PRIVATE or me.md's
  private section; numbers (with their units) and sales words the folder can't back up are flagged; saved to
  `outputs/<date>-<who>.md`.
- Unit test: `quality/tests/unit/system/test_next_yes.py`.

## Part 2: the setup interview
A new install asks the questions of a first sales call and configures KBOS from the answers instead of defaults;
the answers seed the proof folder so the pilot's before and after are measured from day one. Ideas from
hermes-agent's onboarding (the interview as data, never asking what the machine can tell, a resumable answers
record, steps re-runnable one at a time, ending with a real first task), rewritten for KBOS.
- `app/src/kbos/onboard.py`: `STEPS` (business, assistant name and voice, the one folder, the acceptance
  questions, today's baseline, sensitive → local, cloud model and daily cap, local model, topics, competitors),
  `facts()` (memory, NVIDIA, Ollama and its models → `suggest_model`), `plan_changes` → `apply` (a section-aware
  editor that keeps comments), `seed_proof`, the answers record (`data/setup/answers.yaml`, `completed_at`),
  `acceptance` / `score` / `save_acceptance` (evidence + a MEASURED claim).
- `kbos install`: the interview on a fresh install (or an unfinished one); `--answers notes.yaml`, `--interview`,
  `--step <id>`; every change shown before writing; existing installs without those flags behave as before.
  Ends by importing the folder and running the questions live.
- `kbos acceptance [--save]`; sample answers `factory/templates/next-yes/answers.example.yaml`; `docs/setup.md`.
- Tests: `quality/tests/unit/system/test_onboard.py`.
- Live check 2026-10-31, scratch root with customer defaults, Harbor sample documents, local qwen2.5 7B:
  `kbos install --answers` changed 8 settings (comments kept); `kbos acceptance --save` scored 6 of 7 answered with a
  source, 6 of 6 matching the given answers, the truck question "not in your documents"; `kbos pitch --check` then
  listed both measured claims.

## Out of scope
Funding search, syncing the folder into search, a dashboard page, a dashboard or voice version of the interview.

## Acceptance test
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_next_yes.py`; then on a fresh clone, `kbos install --yes`,
open `data/next-yes/CONTEXT.md`, fill `me.md` and one `work/` file, and run `kbos pitch "<who>"`.
Live check 2026-10-31 (local qwen2.5 7B, customer-default settings): the first draft copied me.md's private section
and an invented "2 hours a day" slipped past a bare-number check; both fixed (private section stripped, numbers
checked with their units, sales words flagged) and covered by tests.

## Human check
Owner reads the playbook and one template, and sets `status: done`.
