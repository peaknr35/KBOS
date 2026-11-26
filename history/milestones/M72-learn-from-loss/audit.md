---
type: audit (read-only), through micrograd's training loop
date: 2026-11-11
---
# Audit: how KBOS learns from feedback

Each finding is **OBSERVED in code**. None is shown to make answers worse yet: that needs a loss, which is finding 1.

| # | Finding | Evidence | Why it matters (micrograd's lesson) |
|---|---|---|---|
| 1 | **No loss.** Nothing measures "how wrong" on known answers and learns from it. `kbos acceptance` scores the owner's questions, and evals score cases, but neither feeds back | `cli/commands/setup.py` `cmd_acceptance`; `evals/runner.py` | Without a loss, there's no way to tell whether a change helped |
| 2 | **Counters that never fade.** `helped` / `hurt` only go up; nothing resets or decays them | `memory/loop/reconsolidate.py` `learn()` | The zero_grad lesson: old signal piling up made micrograd's loss climb back to 50, worse than its start of 39 |
| 3 | **Hand-set steps.** Link weights move ±0.05; ranking weighs `0.1 × helped − 0.15 × hurt` (each capped at 5) | `reconsolidate.py:14-16`; `retrieval/recall.py:259-268` | A learning rate should be checked against the loss, not picked once |
| 4 | **Blame for everyone.** A bad answer adds `hurt` to every memory it used | `reconsolidate.py` `learn()` | The chain rule gives each weight its own share; here every memory gets the same share |
| 5 | **The counters reach nothing.** `recency_decay` is off by default, so `helped` / `hurt` don't affect ranking in the live setup | `config.py` (`recency_decay`), `recall.py:200` | Signal that's collected but never used is a stock with no outflow |

What KBOS gets right already: learning never changes content or truth (M29), and the per-layer blame in
`memory/metamemory/attribution.py` names which layer failed (retrieval, memory, reasoning). That's a coarse chain rule.
