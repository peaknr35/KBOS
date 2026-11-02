---
id: M58
title: Guided troubleshooting
status: review
updated: 2026-11-01
---
# M58 — Guided troubleshooting

## Goal
For "something's wrong" questions (no hot water, a printer that won't print, a POS that won't sync), KBOS walks a
playbook: each check rules causes in or out, the cheapest useful check comes next, and a cause is named **only** when
exactly one is left and its confirming check holds. Otherwise it says which check would settle it. The model never
picks the cause. The concept comes from the owner's earlier troubleshooting-assistant project (generic functions
only, no company context).

## Deliverables
- `app/src/kbos/troubleshoot/`: `load`, `validate`, `assess`, `next_check`, `verdict`, `render`, `available`, `find`,
  `match`.
- Playbooks: `data/playbooks/` (yours, `Settings.playbooks_dir`) and `factory/templates/troubleshooting/`
  (`_template.yaml`, the made-up demo `no-hot-water.yaml`). Yours win on the same id. `paths.TROUBLESHOOT_TEMPLATES`.
- Surfaces:
  - `kbos troubleshoot [--list] <id> [--check] [--answer check=answer]… [--approve]` (interactive when no answers
    are given);
  - `/api/playbooks`, `/api/playbooks/{id}/assess`;
  - MCP `troubleshoot` (read only);
  - a status hint in chat when a playbook fits the question.
- `--approve` saves a named cause and its fixes as an approved answer (M57), as the person's choice.
- Tests `test_troubleshoot.py`. Evals `troubleshoot-names-the-cause`, `-correct-stop`, `-contradiction`, `-hand-off`.

## Out of scope
- Writing playbooks automatically from documents (a person authors them from the template).
- A dashboard screen (the API is ready).
- Photo or sensor input.

## Acceptance test
- The full suite and `kbos eval run --provider stub` pass.
- `kbos troubleshoot --check no-hot-water` passes.
- `kbos troubleshoot no-hot-water` asks gas/electric or which taps first. It names "pilot light out" only after the
  pilot is reported out with the other causes ruled out, and says "Not proven until the check shows it worked".

## Human check
Write one playbook for a problem your business really sees, from the template; walk it with a colleague; is the next
check always the one you'd make?
