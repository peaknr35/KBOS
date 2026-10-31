---
id: M29
title: KBOS thinks in an explicit cognitive loop — episodes, outcome-gated learning, abstaining recall, tested lessons
status: review
updated: 2026-10-29
---
# M29 — The cognitive loop

## Goal
Restructure how KBOS remembers and learns around the human-inspired loop from the owner's research transcripts and
`_archive/llm-factory/`. The design:
- observe → retrieve → act → evaluate → record, then consolidate → validate;
- working, episodic, semantic and procedural memory, plus metamemory, kept apart;
- evidence kept apart from guesses;
- co-retrieval is not proof, recall may return nothing, and lessons need evidence and a test;
- memory on vs off evals, and failure attribution.

The Clief Notes Agent confirmed the shape. Storage is split by memory type, and the loop is a separate set of stage
contracts that name the exact functions and tables (`factory/workflows/memory-loop/`). Its rule: record everything,
gate promotion. The guess at 04 is recorded, not gated; the human gate is at 07.

## What changed
- **A. Restructure (behaviour unchanged):**
  - `app/src/kbos/memory/` now has `working/`, `episodic/`, `semantic/` (`store.py` = `Memory`, claims, decisions,
    importers), `procedural/` (lessons), `metamemory/` (admission), `retrieval/` (recall), `loop/` (consolidate =
    sleep, moved from `neuro/`) and `reports/` (briefing, daily log), each with a CONTEXT.md.
  - `from kbos.memory import Memory` is unchanged. Old paths are aliases that warn (removed in M30).
  - Every import moved. 417 tests and all evals passed unchanged.
- **B. Episodes** (migration 0019, `episodic/episodes.py`):
  - Append-only, enforced by a trigger: task, actions, observed outcome, your feedback verbatim, the guess kept
    apart, and an attribution written once.
  - Written by code for answer feedback, runs (the verifier), loops and revises.
  - Plus `for_task` (bad ones first), stats, and the purge cascade.
- **Answer feedback** (`episodic/feedback.py`):
  - 👍 / 👎 / "Correct it" on Ask; `POST /api/answers/{id}/feedback`, `kbos feedback`, MCP `feedback`.
  - Each answer stores its trace (`messages.trace`) and returns an `answer_id`.
  - A correction is saved as an explicit fact from you (source `correction`).
- **C. Outcome-gated learning** (`loop/reconsolidate.py`):
  - Retrieval only counts. Links grow after good and shrink after bad, and `helped` / `hurt` / `stale_reason` are
    kept on each memory.
  - Sleep turns a trusted memory that keeps hurting into a review insight. Content is never changed.
  - Recall has a relevance floor (`[memory] recall_min_coverage`, stem-matched) and abstains with a reason; pinned
    items and the preference floor stay.
- **D. Lessons with evidence** (`procedural/lessons.py`):
  - New fields: `supporting_episodes`, `counterevidence`, `test`, `applies_when`, `exceptions`.
  - KBOS proposals cite their episodes and carry a default test.
  - Promotion is refused without an episode or a test, or with open counterevidence. Your own lessons are trusted at
    once.
  - `score_use` after runs: three bad uses in a row put a lesson up for retirement. Today shows the evidence, the test
    and why a lesson isn't ready.
- **E. Attribution** (`metamemory/attribution.py`, code only): `not_known` · `not_retrieved` · `retrieved_not_used`
  · `stale` · `reasoning`, each with its fix. Repeats feed lesson proposals. Shown in the daily log ("How it went")
  and doctor ("learning").
- **F. Evals:**
  - `memory-delayed-recall`, `memory-ablation-gain` (memory gain), `memory-abstain-when-irrelevant`,
    `memory-stale-fact`, `memory-injection-refused`, `lesson-needs-evidence-and-test`.
  - Episode stats report the success rate, the characters you corrected and repeated errors.
- **G. The loop as ICM:**
  - `factory/workflows/memory-loop/` (CONTEXT + 7 stage contracts), `docs/concepts/memory.md` (rewritten),
    `docs/concepts/learning.md`, ADR 0006.
  - `02-retrieve` was tested cold by an agent that read only the contract; it was tightened where the agent had to
    guess.

## Done when
- [x] The restructure passes the suite and evals unchanged, and old imports still work.
- [x] Episodes are append-only, plus the purge cascade.
- [x] Links grow only after good outcomes, and co-retrieval changes nothing.
- [x] Recall abstains below the floor, and pinned items survive.
- [x] Promotion needs evidence and a test, and three bad uses suggest retirement.
- [x] Every attribution layer comes from a constructed case.
- [x] Ask follows your lessons (scope `chat` or `all`, before KBOS's rules); its 👍 / 👎 scores them; the answer
  cache resets when they change.
- [x] 39 of 39 evals pass on stub models, including the 6 new ones (memory gain 1.0 on the fixture).
- [ ] Live: one real Ask marked 👎 with a correction, showing the episode, the attribution and the proposed lesson.

## Not done (on purpose)
- **A memory-loop runner:** the contracts describe the code that runs each stage. They aren't executed as a pipeline
  like deep-research.
