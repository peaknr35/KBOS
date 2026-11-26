---
id: 0010
status: proposed
date: 2026-11-11
---
# 0010 — Keep what's true and guard it, instead of remembering everything

## Context
KBOS was built and pitched like the other AI memory products: store notes and memories, recall them for any AI tool.
The owner's own experience (2026-11-11) is a different problem. An AI acted on a stale fact, context had to be
re-explained in every tool, and agents broke the codebase with changes whose reach they couldn't see. Each change made
the next one costlier: a reinforcing loop that storing more feeds (context rot) rather than fixes.

Early research points the same way (all grade B: abstracts and summaries, not yet read in full): the field is moving
from "can it recall" to "does it know a memory is no longer valid"; picking the current value by a fixed rule beats
asking the model; telling an agent which tests a change touches cuts regressions, while procedure-only instructions
made them worse. Competitors own single links (recall, temporal facts, code checks). No one found joins *what's true
now*, *who decided it* and *what a change touches* at the moment an AI acts. That's a hypothesis, not yet checked
with users.

## Decision (proposed; the owner accepts or rejects it)
- KBOS's job is a **source of truth and a change guard** for people who run their work through AI tools: keep what's
  true now and who decided it, and tell every AI tool what a change touches before it acts.
- Features are admitted by the eight principles in `docs/principles.md` and their admission test.
- The first new capability (M71, the change guard) is gated on a hand test on KBOS's own repo
  (`history/milestones/M71-change-guard/hand-test.md`). If briefed tasks don't break less, it isn't built.
- Positioning (draft): "Every AI speaks its maker's language. KBOS makes them all speak yours: what's true now, who
  decided it, and what a change will break, told to every AI tool before it acts."

## Consequences
- Recall quality stays necessary but stops being the headline; KBOS doesn't compete on recall benchmarks.
- More storage, more connectors and more screens need a stronger reason (they add stocks, not loops).
- The trust rules (P1) become the product's centre, and every bypass is a release blocker.
- Risk: the hypothesis is unproven. If the hand test fails, the change guard is dropped and the positioning goes back
  to the trust rules alone.
