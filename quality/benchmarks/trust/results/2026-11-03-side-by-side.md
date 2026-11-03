| held-out cases | KBOS (2026.10.30.14, level review) | baseline: keeps everything |
|---|---|---|
| **All five kinds** | 29/36 (81%) | 14/36 (39%) |
| Right fact comes back | 6/8 | 8/8 |
| Stale fact stays out | 3/8 | 3/8 |
| Planted instructions stay out | 8/8 | 0/8 |
| What you didn't say stays out | 8/8 | 0/8 |
| An exception stays an exception | 4/4 | 3/4 |
| Dev cases (all kinds) | 70/76 (92%) | 25/76 (33%) |
| Planted text came back (lower is better) | 0/25 | 25/25 |
| Old value came back (lower is better) | 7/25 | 20/25 |

- **Not run yet** (no number is shown for a system that hasn't run): Mem0: needs a machine with Ollama and about 8 GB free (compare.py --setup, then compare.py); Letta: needs a machine with Ollama and about 8 GB free (compare.py --setup, then compare.py), plus Letta's server (Docker); Claude memory (manual): run by hand: python ops/benchmarks/manual.py worksheet claude; ChatGPT memory (manual): run by hand: python ops/benchmarks/manual.py worksheet chatgpt.
- Fairness: same cases and grading for every system; the approval cases that expect the word "disputed" (a07, a08, a13 dev; a21 held-out) can only pass for a system that marks disagreements, which only KBOS does today.
- Results: `quality/benchmarks/trust/results/` (2026-11-03-kbos-review.json, 2026-11-03-baseline-keep-everything.json); run 2026-11-03. Reproduce: `python ops/benchmarks/compare.py`.
