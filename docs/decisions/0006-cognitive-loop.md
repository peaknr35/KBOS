---
id: 0006
status: accepted
date: 2026-10-29
---
# 0006 — Memory as an explicit cognitive loop: record everything, learn from outcomes, gate promotion

## Context
KBOS's memory was one package where facts, lessons, recall and consolidation sat side by side. It learned links from
co-retrieval: memories recalled together were wired together, whether or not the answer was any good. Nothing kept a
record of *what happened* (attempt, outcome, your feedback), recall always filled its budget, KBOS-proposed lessons
carried no evidence, and nothing said which layer failed when an answer was wrong. The owner's research (CoALA's
memory types, complementary learning systems, AutoMem's metamemory, REALM's retrieval-driven reconsolidation, and
llm-factory's escalation ladder) pointed the same way.

## Decision
1. **One folder per kind of memory** in `app/src/kbos/memory/`: working, episodic, semantic, procedural, metamemory,
   plus retrieval, loop (the background stages) and reports. The public API (`Memory`) is unchanged.
2. **The loop is specified separately** from the code that implements it: `factory/workflows/memory-loop/`, one
   contract per stage (does / reads / writes / success / skip if, naming exact functions and tables).
3. **Episodes are append-only** (a database trigger) and keep your feedback verbatim and the agent's guess apart.
4. **Learning is outcome-gated.** Links grow only after a good outcome and shrink after a bad one; co-retrieval alone
   changes nothing. Learning never edits memory content.
5. **Recall may abstain** below a relevance floor instead of padding the packet.
6. **Record everything, gate promotion.** A KBOS-proposed lesson becomes trusted only with supporting episodes, a test
   and no open counterevidence, then your approval. Lessons you write are trusted at once.
7. **Failures are attributed by code** to a layer (not known, not retrieved, retrieved not used, stale, reasoning),
   so the right part is fixed.
8. **Model training is the last rung** (the adapter lab, M30): behaviour only, local models only, only with proof.

## Consequences
- Associative links now grow slowly, only with feedback; without 👍 / 👎 they fade by decay. That's intended.
- The old import paths (`memory/policy.py`, `neuro/sleep.py`, …) are aliases that warn, removed in M30.
- Lessons proposed before M29 have no episodes, so they can't be approved until one supports them.
- Plans: `history/milestones/M29-cognitive-loop/spec.md`, `M30-adapter-lab/spec.md`.
