# memory/procedural/ — how to do things

One job: standing instructions that change how agents work. `lessons.py`: saved lessons (scopes all / role / team /
specialist) and objectives; `for_task` + `block` feed `context/compiler.py` before KBOS's rules; proposals from
recurring issues are never used until you approve them. `skills.py` (M38): skills learned from repeated **success**
(3 independent passed runs of the same shape → a proposed SOP; bodies in `skill_versions` via `semantic/store.py`
`save_skill`); `for_run` gives approved ones to workers. Human check: Today's learning review, `kbos skill review`.

- **Human check:** Today's "Lessons to review"; retiring a lesson is the rollback.
- **Load / Skip:** load when changing how lessons are proposed, approved or used; skip `semantic/`.
