# 07 · Validate — the one human gate: only what has evidence, a test and your OK becomes trusted

**Does:** promotes proposals to trusted memory, or rejects or retires them.

**Called by:** `lessons.set_status(…, "active")` (`app/src/kbos/memory/procedural/lessons.py`; refuses while
`promotion_problems()` lists anything), the Today review (`/api/lessons`), `claims.approve_pass()` and your approvals
on the Memory screen (`semantic/claims.py`), release rollback.

**Reads:** proposed `lessons` (supporting episodes, counterevidence, test); draft `claims`; insights.

**Writes:** `lessons.status` (active / retired), `claims.status`, the active release.

**Success:** a KBOS-proposed lesson becomes active only with ≥ 1 supporting episode, a test that could prove it
wrong, no open counterevidence, and your approval; retiring is the rollback; claims need ≥ 2 independent memories
with your voice.

**Skip if:** nothing proposed.

**Human check:** this stage *is* the human check: Today → "Lessons to review", the Memory screen for claims.
