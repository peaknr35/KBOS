# factory/ — the rules every run reads (configure once)

## Purpose
Stable inputs, separate from the product (`data/`): settings, agent personas, safety policies, the research
pipeline's stage contracts, JSON schemas, copyable templates, and the playbooks coding agents follow.
Edit these to change *how* KBOS behaves; never write run output here.

## What's here
| Folder | Holds | Read when |
|---|---|---|
| `config/` | `settings.example.toml` (copy → `settings.toml`, yours, gitignored), `agents/*.yaml` personas, `policies/*.yaml` tool safety, `wiki/SCHEMA.md` | changing models, personas, tool rules, wiki style |
| `workflows/deep-research/` | the 4-stage research pipeline: one `CONTEXT.md` contract per stage + evidence rules | changing how research runs |
| `rubrics/` | grading specs for deliverables: task-definition, completeness, principles, voice, publish-safety (`kbos grade`, spec `**Rubrics:**`) | changing how reports are judged before they reach you |
| `contracts/` | JSON Schemas for spec, evidence, report, verification, context manifest | changing a stage's output shape |
| `templates/` | copy, don't start blank: folder CONTEXT, stage, persona, eval case, milestone spec, workflow | creating any new folder or file of those kinds |
| `kits/` | ICM tools that ship with KBOS: icm-architect, website-icm-architect, repo-rebirth, discovery-to-scope, meeting-to-package | building or checking an ICM workspace; they ship in the Claude Code plugin |
| `playbooks/` | how coding agents restructure, add a feature, recover a stuck run | before doing one of those jobs |

## Inputs → outputs
Read by `app/src/kbos` through `kbos.paths` (one line per location). Nothing writes here at runtime except you.

## Invariants
- No secrets: keys live in `.env`. `config/settings.toml` is personal and gitignored.
- A stage contract and its schema change together, in the same commit.

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`config/`, `contracts/`, `kits/`, `playbooks/`, `rubrics/`…), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../app/`, `../changelog/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/integration/test_runtime.py`
Skip: everything else in the repo while editing a persona or policy.
