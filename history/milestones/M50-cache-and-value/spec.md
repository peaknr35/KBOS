---
id: M50
title: Cache-friendly context and a model value scoreboard
status: review
updated: 2026-10-30
---
# M50 — Cache and value

## Goal
Cut what every call costs (stable prompt prefixes the provider can cache) and measure intelligence per dollar and
output tokens per task on your own evals and use.

## What changed
- Prompts lead with their stable part (chat: rules + profile; workers: persona, contract, rules, tools, output shape);
  `ChatRequest.cache_prefix`; Anthropic `cache_control` on it; cached tokens read for Anthropic and OpenAI; prices take
  optional cached/cache-write rates; the ledger and brain stats show cached tokens and $ saved.
- `eval_results.tokens_out` (migration 0027); `run_evals(model=)`; `kbos eval compare --models`; `evals/scoreboard.py`;
  `kbos models score|use`; `/api/evals/scoreboard`; the Evals screen's "Model value" card.

## Done when
- [x] Stable prefix first, cached for Anthropic, cached tokens priced and shown (`test_prompt_cache.py`).
- [x] Scoreboard maths, honest unpriced models, recommendations, `models use` (`test_scoreboard.py`).
