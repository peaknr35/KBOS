# How KBOS learns, seen through micrograd

A neural network learns by a short loop: make a guess, measure how wrong it is (the **loss**), work out which way each
weight should move (the **gradient**), take a small step (the **learning rate**), and clear the old gradients before
the next step (**zero_grad**). Karpathy's micrograd shows the whole thing in about 150 lines of Python. (A transcript
of a video walking through it is in your knowledge: ask "what does zero_grad do in micrograd?".)

KBOS is **not** a neural network. It doesn't train a model, and it never learns what's true: only the owner decides
that (principles P1, P7). But KBOS does adjust a few numbers from feedback: links between memories and how memories rank.
Holding those against micrograd's loop shows what's missing. This is an analogy, used as a checklist.

```
micrograd:  forward (predict) ──▶ loss ──▶ backward (gradients) ──▶ update (step) ──▶ zero_grad ──▶ next step
KBOS:       answer a question ──▶  ?   ──▶ helped / hurt counters ──▶ links ±0.05  ──▶    (never) ──▶ next answer
```

| micrograd | KBOS today | What's missing |
|---|---|---|
| **Loss**: one number for how wrong it is, on examples with known answers | No loss drives learning. The acceptance check (your own questions with right answers) and eval pass rate exist, but nothing learns from them | A loss KBOS can see: wrong answers on your own questions |
| **Gradient**: how much the loss moves when one weight moves | `helped` / `hurt` counters: +1 for every memory a good or bad answer used (`memory/loop/reconsolidate.py`) | A signal that says which memory actually mattered |
| **zero_grad**: clear old gradients each step. Without it, the loss drops, then climbs back past where it started | The counters never reset or fade. A memory that hurt one answer long ago is marked down forever (capped at 5) | Old feedback fading on purpose |
| **Learning rate**: a small step, chosen and visible | Hand-set: links grow or shrink by 0.05; ranking uses `0.1 × helped − 0.15 × hurt` (`retrieval/recall.py`) | Steps checked against a loss, not picked by hand |
| **Chain rule**: each weight gets its own share of the blame | A bad answer marks every memory it used as "hurt", whether or not it caused the mistake | Credit per memory, not per answer |
| **Gradient check**: nudge one weight and see the loss move (the video does this by hand) | None | A nudge test on your own questions |

One more thing the table hides: `recency_decay` is off by default, so in the live setup `helped` and `hurt` don't reach
ranking at all. The counters are kept, but nothing reads them.

## What this changes
- **Principle P9 — learn against a loss you can see** (`docs/principles.md`): any number KBOS changes from feedback
  must name the loss it lowers, use a chosen step, forget old evidence on purpose, and pass a nudge check.
- **M72** (`history/milestones/M72-learn-from-loss/`): the audit of the points above and a proposed spec. KBOS would
  learn a handful of ranking knobs from your acceptance questions, nudge-test style. It's gated: there's nothing real
  to learn from until you have at least 20 of your own questions with right answers.
