# 04 · Evaluate — how did it turn out, and if badly, which layer failed?

**Does:** classifies the outcome and, for a bad one, works out which layer failed — by code, no model.

**Called by:** your 👍 / 👎 / correction: `feedback.give()` (`app/src/kbos/memory/episodic/feedback.py`); a run's
verifier verdict (`runtime/scheduler.py`); a loop's judge scores (`runtime/loop.py`).

**Reads:** the answer's `messages.trace`; `metamemory/attribution.attribute()` reads `memories` (status, stale marks),
`knowledge.search` and `Memory.search` for the corrected answer's terms.

**Writes:** nothing itself; hands 05 the outcome (`good | bad | passed | failed`), your words verbatim, and the layer:
`not_known` · `not_retrieved` · `retrieved_not_used` · `stale` · `reasoning`, with its fix (`attribution.FIX`).

**Success:** every outcome is classified; your feedback is kept word for word; the attribution says which part to fix.

**Skip if:** no outcome yet (still running); feedback already given for this answer.

**Human check:** none here — the layer is a guess, recorded so patterns show; you confirm or overrule at 07.
