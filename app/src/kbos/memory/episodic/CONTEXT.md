# memory/episodic/ — what happened

One job: an append-only record of each attempt: the task, what was used, the outcome code observed, your feedback in
your words, and the agent's interpretation kept apart as a guess. Episodes are the evidence lessons and attribution
cite. (M29 phase B: `episodes.py`, `feedback.py`.)

`work.py` (M37) is the capture step of the learning loop: a run that finishes done becomes one **work record**
(brief, done-when, deliverable, rubric verdicts, decisions), its deliverable searchable in collection `work`;
`similar()` feeds "Similar past work" to the next task; every rubric verdict is kept (`rubric_verdicts`) for
`rubric_health()`. Failed runs stay episodes only.

- **Writes:** `episodes` rows (never memories), `work_records`, `rubric_verdicts`, and the work document.
  **Human check:** the Memory screen lists episodes with outcomes; `kbos work` lists finished work.
- **Load / Skip:** load when changing what is recorded after an answer or run; skip `semantic/`.
