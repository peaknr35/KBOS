---
id: 0004
status: accepted
date: 2026-10-24
---
# 0004 — A Jev "Judge" subagent for decisions; LLMs keep the writing

## Context
Several KBOS decisions were fragile heuristics: regexes decide what's worth remembering, keyword coverage decides whether
retrieved passages are good enough, a regex flags prompt injection, and the verifier only checks that a citation id
exists. Asking an LLM each of these is slow, costly, and uncalibrated.

## Decision
Add a Judge subagent backed by Jev (TypeSafe's decision model): narrow `noul`/`choice` questions with calibrated
probabilities, ~$0.04 per million input tokens. All questions + thresholds live in `app/src/kbos/judge/questions.py`;
code maps answers to outcomes. It is optional: off without `TYPESAFE_API_KEY`, in privacy `local`, and in public mode.
Any failure falls back to the previous heuristic (a failed call is never a "no").

## Consequences
- Better memory admission (calibrated "review" band instead of guessing), less wasted context (irrelevant passages
  dropped before the LLM is paid), real claim-level citation checks.
- One more external service that sees text (questions, passages) — disclosed in Settings; secrets are stripped first.
- Thresholds are starting values (TypeSafe guidance); tune them with eval cases, not single examples.
