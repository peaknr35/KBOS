---
id: M41
title: Senses and nerves — what each brain sees, hears, touches, tastes and smells; connections; optional thinking
status: review
updated: 2026-10-30
---
# M41 — Senses and nerves

## Goal
Each brain should have senses and keep learning, and nerves should connect the brains. All of it real, as the brain
view's rule demands.

## What changed
- **`brains/senses.py`:**
  - sight: imports and sources read; hearing: watched folders, connectors and what they brought in; touch: tools and
    files; taste: rubric verdicts (and 👍 / 👎 at the top); smell: stale, contradicting or duplicate insights.
  - Each sense gives its latest items, a count for the last hour, and its source, or "nothing yet".
  - `learning()`: documents, memories and work per day over 30 days.
- **`brains/nerves.py`:** edges between sibling brains from shared vocabulary terms and wiki pages compiled from
  both. Answers record `cited_scopes`, so an answer drawing on two brains sends a signal along their nerve.
- **`consolidate.insight()`:** insights land in the brain their memories share.
- **`brains/reflect.py` + `[brains]`:**
  - Optional background thinking, off by default, on a local model only, capped per day and by the budget.
  - It writes a "thought" insight labelled as a model's reflection.
  - `POST /api/brains/think` runs one thought now.
- **Web:** a SENSES tab (five senses, learning sparkline, "Let this brain think once"), and nerves drawn between the
  dots with signals along them.

## Done when
- [x] Senses are real items or "nothing yet", each with its source.
- [x] Nerves come from shared terms, and insights land in their brain.
- [x] Thinking is off by default, refuses cloud models, and writes a labelled thought.
- [ ] Live, your eyes: the SENSES tab inside a project; one "think once" after Ollama is reinstalled.

## Not done (on purpose)
- **Smell from slow searches and injection flags:** they aren't stored per brain yet.
- **Nerves from memory sources or work-record evidence:** those don't point at documents yet. They'll count once they
  do.
