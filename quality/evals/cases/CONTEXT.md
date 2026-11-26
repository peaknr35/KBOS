# quality/evals/cases/ — one YAML per behavior that must not regress, grouped by area

Find the case by group, then open that group's guide. Never list or read them all.

| Group | Holds | Files |
|---|---|---|
| `memory/` | what KBOS keeps and who may change it | 58 |
| `knowledge/` | answers from documents: citing, abstaining, search, vocabulary | 17 |
| `learning/` | learning from outcomes: lessons, loops, promotion | 15 |
| `runs/` | research runs, teams, the council, the board, specs and code gates | 19 |
| `system/` | security, troubleshooting, voice, speaking up, brains and the Context Lab | 16 |

| `learning-*.yaml` | the learning loop (M37–M38): finished work captured + searchable, failed work not, past work reaches the next task, skills need 3 independent passes and your approval, owner-model changes need evidence and approval |

New case: copy `factory/templates/eval-case.yaml` to `<area>-<name>.yaml`. Runner: `app/src/kbos/evals/runner.py`.

## Work here (the contract)
- **Load:** this file, then the one group's guide.
- **Skip:** every other group.
- **Process:**
    1. Pick the group by the case's `area` (the runner reads every subfolder, so the folder is for people and agents).
    2. One behaviour per case; never edit a case after a run that reported it.
    3. Run `kbos eval run --provider stub --strict`.
- **Outputs:** one case file in one group, and its row in that group's guide.
- **Human check:** The owner reads the run's last line: all pass, no REGRESSED case.

## Verify
`kbos eval run --provider stub --strict`
