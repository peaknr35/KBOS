# Receiver and evidence

## The receiver
**Me, every day.** I run my own work, my projects and my AI tools (Claude Code, Codex, Cursor) on KBOS. It is the
memory they all share, and the guard that keeps them out of my secrets and my clients' folders. Next receivers: owners
who run several companies or serve several clients (see [the ask](the-ask.md)).

## Evidence that it is used
From my own KBOS install, **24 October to 11 November 2026** (counts only, read from the database; no content shown):

| What | Count |
|---|---|
| Memories recorded (each with source, date and trust) | **830** |
| … still active after my review and later corrections | **439** |
| Documents imported from my own folders | **about 63,000** |
| Conversations through KBOS | **33** |
| Research runs finished by the worker crew | **12** |

Today's index, rebuilt on 16 November: **53,595 documents across 88 projects, about 1.1 million searchable
passages.**

## Evidence that it works
| Check | Result | How to see it yourself |
|---|---|---|
| **Trust benchmark** (112 cases in five kinds; a third held out and never used for tuning; graded by code, not by an AI) | held-out: **KBOS 29/36 (81%)** vs a keep-everything baseline **14/36 (39%)**; planted instructions kept out **8/8** vs 0/8 | [`../docs/benchmark.md`](../docs/benchmark.md), `kbos trustbench` |
| **Automated tests** | **1,300+** tests run on every change | `.venv/Scripts/python -m pytest -q`, [`../quality/`](../quality/CONTEXT.md) |
| **Quality evals** | **126** strict cases run on every change (126/126 at the 13 Nov QA run) | `kbos eval run --provider stub --strict` |
| **Independent bug hunt** (13 Nov) | three reviewers reproduced **24** bugs; each fixed behind a test that failed first, then verified by a separate reviewer who never saw how they were fixed | [`../history/milestones/M74-bug-sweep/spec.md`](../history/milestones/M74-bug-sweep/spec.md) |
| **Every folder explains itself** | `check_icm.py`: every folder has a `CONTEXT.md` contract | `python ops/scripts/check_icm.py` |

## What isn't proven yet (said plainly)
- **Stale facts are the weak spot:** 3/8 on the held-out cases, the same as the baseline.
- **No outside pilot yet.** The receiver so far is me; the first outside pilot is [the ask](the-ask.md).
- **Not yet measured against Mem0 or Letta** on the same cases; that comes once they can be run fairly.
