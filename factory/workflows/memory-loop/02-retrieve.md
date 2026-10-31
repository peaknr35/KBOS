# 02 · Retrieve — bring the right memories into the task

**Does:** builds a small recall packet for one request: what KBOS remembers that matters to it, within a token budget
and the request's scope, and nothing else.

**Called by:** `Memory.recall(query, profile, budget_tokens, scope)` (`app/src/kbos/memory/semantic/store.py`) →
`recall()` (`app/src/kbos/memory/retrieval/recall.py`), from answers, worker context, the council, `recall_memory`.

**Reads** (every query: `status='active'`, `scope IN ('global', <request scope>)`, kinds for the profile):
- profiles (`PROFILE_KINDS`): `answer` = preference, fact, decision, thread, commitment, note; `act` = preference,
  commitment (+ approved skills). Any other name is treated as `answer`.
- `memories` with `pinned=1`, newest `updated_at` first;
- the 3 newest preferences by `updated_at` (`PREFERENCE_FLOOR`), only if the profile includes preferences;
- `memories_fts` keyword matches on the request's key terms (bm25 order), and embedding neighbours when embeddings are on;
- `associations`: up to 3 memories linked (weight ≥ 0.5) to the top 4 matches, same status, kind and scope filters;
- then (in `Memory.recall`) active approved claims from the current release that match the request.

**Order and budget:** pinned → preference floor → matches by relevance → linked. Lines are added in that order until
`budget_tokens` (≈ 4 characters a token) is reached; whatever comes later is left out, so the floor is never cut
before a match.

**Writes:** nothing durable. Returns `RecallPacket(text, ids, items, tokens, matched_ids)`. `matched_ids` = keyword or
embedding matches only (not pinned, the floor, or linked). The caller records `ids` in the context manifest.
Use counts and links change later, in `Memory.mark_recalled` (05-record), never here.

**Floor:** a keyword match must share `[memory] recall_min_coverage` (0.34) of the request's key-term stems. If no
match clears it (and no approved claim matches), `abstained=True` with a reason; pinned items and the floor stay.

**Success:** every line is an active memory from an allowed scope with its date; the packet fits the budget.

**Skip if:** public mode (the caller doesn't call recall: nothing is stored).

**Human check:** the Ask "why" panel / a run's manifest lists the recalled memory ids.
