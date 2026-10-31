# 06 · Consolidate — while you're away, find structure; propose, never decide

**Does:** builds structure across memories and episodes and turns repeats into proposals for 07.

**Called by:** `consolidate()` (`app/src/kbos/memory/loop/consolidate.py`, the "Sleep" job; `sleep_loop` when idle,
`kbos sleep`); `lessons.note_issues()` when a run, loop or answer reports an issue.

**Reads:** `memories`, `associations`, `episodes`, `lesson_signals`, due `decisions`, the board.

**Writes:** tags, new synapse links and decay; `insights` (near-duplicates, themes, stale threads, memories that hurt
answers); draft `claims` + a release; `lessons` with status `proposed`, citing their supporting episodes and a test.

**Success:** nothing's content is edited or deleted; every proposal cites its evidence.

**Skip if:** another job is running; the daily budget cap is reached (synthesis); public mode.

**Human check:** none here — everything it makes waits at 07.
