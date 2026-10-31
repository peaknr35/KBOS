# 05 · Record — keep what happened, and let the outcome (not co-retrieval) reshape links

**Does:** appends one episode per attempt and applies the outcome to the memories that were actually used.

**Called by:** `episodes.record()` / `episodes.record_run()` (`app/src/kbos/memory/episodic/episodes.py`) from
feedback, the verifier, loops and `revise_run`; `Memory.learn_from_outcome()` → `loop/reconsolidate.learn()`.

**Reads:** 04's outcome; the run's manifests (`episodes.run_lesson_ids`).

**Writes:** `episodes` (append-only: a trigger refuses edits; only `attribution` is set once); `associations`
(grow only after good, shrink after bad); `memories.helped` / `hurt` / `stale_reason`; `lessons` supporting episodes
or counterevidence (`lessons.score_use`, 3 bad in a row → up for retirement).

**Success:** the episode holds the task, what was used, what code observed, your words, and the agent's guess apart;
co-retrieval alone changed no link.

**Skip if:** public mode.

**Human check:** none: record everything. The Memory screen lists episodes and each memory's helped / hurt.
