# memory/working/ — what's in mind for this task

One job: the small, temporary context for the task in hand. It is built per task by `context/compiler.py`
(`compile_context`: persona, stage contract, lessons, recall packet, evidence) and recorded in the context manifest;
`temp:` notes are refused by admission so nothing temporary becomes long-term.

- **Reads:** the task, `retrieval/recall.py`, `procedural/lessons.py`. **Writes:** nothing durable.
- **Human check:** a run's manifest shows exactly what was in mind (memory ids, lesson ids, evidence ids).
- **Load / Skip:** load `context/compiler.py` when changing what a worker sees; skip the rest of `memory/`.
