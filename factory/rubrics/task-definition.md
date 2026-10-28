# Rubric: task definition — "Is this task actually delegatable?"

**Grades:** the task or spec itself, before any worker starts. `kbos dispatch` already runs the deterministic part
(`delegatable()` in `app/src/kbos/runtime/schemas.py`); this rubric is the judgment part.

## Checklist (any miss = BOUNCE)

1. **Done-state is testable.** A stranger could look at the output and say yes or no. "Improve the landing page"
   bounces; "Rewrite the hero section to lead with the case study, under 40 words" passes.
2. **Constraints stated.** What must not change, which tools or sources to use or avoid, length and format limits.
3. **Inputs named.** The task names its files, notes, URLs or earlier runs instead of hoping the worker guesses.
4. **Escalation defined.** What to do when blocked: ask (the run waits for you), never improvise around a paywall,
   a missing permission or a missing fact.
5. **Right-sized.** Finishable in one run (at most 4 questions). Bigger means split it.

## Output contract

```
VERDICT: DELEGATABLE | BOUNCE
MISSING: [numbered list of what the task needs before a worker can run it]
SHARPENED REWRITE: [the task rewritten to pass; guesses marked ASSUMPTION]
```
