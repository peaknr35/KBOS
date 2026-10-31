# 01 · Observe — decide what of what you said is worth keeping

**Does:** turns your own words into memories: what is a fact, preference, decision or open thread, how much to trust
it, and whether it contradicts something already known.

**Called by:** `Memory.observe(text, source, scope)` and `Memory.remember(...)` (`app/src/kbos/memory/semantic/store.py`)
after every question (`knowledge/answer.py`), a correction (`episodic/feedback.py`), WhatsApp, imports.

**Reads:** `metamemory/admission.py` (`classify`, `gate`, `trust_for`, the injection and secret checks); active
`memories` to find a rival (duplicate → add a source; contradiction → `conflict`).

**Writes:** `memories`, `memories_fts`, `memory_sources` (only `semantic/store.py` writes them).

**Success:** each kept sentence has a kind, a trust level from who said it, a source, and a scope; duplicates add a
source, never confidence; an implicit contradiction keeps both as `conflict`.

**Skip if:** public mode; the text is the assistant's own output (never observed); `temp:` notes; secrets.

**Human check:** the Memory screen shows each memory's source and trust; approve, correct or forget there.
