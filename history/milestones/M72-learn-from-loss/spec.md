---
id: M72
title: Learn from a loss you can see — ranking knobs tuned on the owner's own questions
status: proposed
updated: 2026-11-11
---
# M72 — Learn from a loss you can see (proposed, not built)

> Gate: build only when (a) the owner has an acceptance set of at least 20 of their own questions with right answers
> (from real use or the first client), and (b) a baseline loss on it is recorded. Under the freeze: written, not built.
> Serves principle P9 (and respects P1 and P7). Findings: `audit.md`.

## The loop, micrograd's shape
```
answer the acceptance questions ──▶ loss ──▶ nudge one knob, answer again ──▶ keep the step only if the loss falls
       (forward)                  (how wrong)        (the gradient, by finite difference)        on held-out questions
```

## What's new (only if the gate passes)
1. **The loss.** On the acceptance set: the share of questions answered wrong, or right but from the wrong source.
   Recorded with its date, every round. Code-graded (`must` / `must_not`, as the trust benchmark does), no LLM judge.
2. **The knobs it may learn (a handful, nothing more).** The helped/hurt weights in ranking, the recency half-life per
   kind, a per-source boost in ranking. Never memory content, trust levels or what's true (P1, P7).
3. **The gradient, the simple way.** Finite differences, like the video's nudge check: change one knob a little, rerun
   the questions, see which way the loss moves. With five or so knobs and twenty questions, that's cheap, needs no
   neural network, and every step can be explained.
4. **zero_grad.** Each round starts from fresh measurements. `helped` / `hurt` get a time decay (a half-life), so
   feedback fades on purpose instead of piling up.
5. **The step.** One small, fixed learning rate. A knob changes only if the loss also falls on the held-out half of
   the questions (no tuning on the batch that reports, the rule `quality/evals/heldout/` already follows).
6. **Shown to the owner.** In Today: "loss 0.30 → 0.25; recency half-life for facts 90 → 120 days, because…". Every
   round can be undone.

## Out
- Learning from simulated buyers, AI-written answers or eval cases the agent wrote.
- Changing facts, decisions or trust; any model training or fine-tuning.
- Automatic rounds before the owner has seen one run by hand.

## Verification (when built)
- Unit tests: the loss on a fixed set; a knob that lowers the loss on the training half but not the held-out half is
  **not** kept; decay lowers old `helped` / `hurt`; no round touches `memories.content` or `trust`.
- Plant the bug first: remove the held-out check, and a test with a planted overfit knob must go red.
- The first round runs by hand with the owner watching, before any scheduled run.
