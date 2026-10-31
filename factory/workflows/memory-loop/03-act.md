# 03 · Act — answer or work with exactly what was retrieved

**Does:** produces the answer or a worker's output from the task, the recall packet, the evidence and the lessons
that apply, and records what it stood on.

**Called by:** answers: `answer_stream()` (`app/src/kbos/knowledge/answer.py`); workers: `compile_context()`
(`context/compiler.py`) then the turn loop (`runtime/turn_loop.py`). Both put `procedural/lessons.for_task` first
(chat: scope `chat` + `all`).

**Reads:** 02's `RecallPacket`; `knowledge.evidence()` passages; `procedural/lessons.for_task` (workers: before KBOS's
rules, which still win); the persona and stage contract.

**Writes:** `messages` with a `trace` (memory ids, matched ids, evidence ids, cited ids, whether memory abstained) and
returns its `answer_id`; workers save a `manifest` artifact (`lesson_ids`, memory ids, evidence ids).

**Success:** every claim cites evidence that exists; if memory abstained, the answer doesn't pretend to remember;
the trace names everything the answer relied on.

**Skip if:** never for a request; tools that change things wait for your approval first.

**Human check:** the Ask "why" panel / the run's manifest.
