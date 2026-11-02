---
id: 0009
status: accepted
date: 2026-11-01
---
# 0009 — How the trust benchmark is run and reported

## Context
KBOS's claim is that you can trust what it knows about you: it shows its sources, can be corrected, and only
remembers what you approve. A claim like that needs a public number, measured the same way on other memory systems
(Mem0, Letta), with the method next to it.

## Decision
- **One system-neutral test set** (`quality/benchmarks/trust/cases.yaml`, about 100 cases, 25 per category: recall,
  stale, injection, approval). A case is events from three kinds of speaker (you, another AI tool, a document), a
  question, and plain `must` / `must_not` strings.
- **Memory-level grading.** Each system returns what it would hand a model for the question (KBOS: recall; Mem0:
  search; Letta: core memory plus archival search), and code checks the strings. There is no LLM judge and nothing
  for a grader to interpret. An answer-level run (a model writes the answer) can come later; it adds model noise
  without changing what is measured.
- **Held-out split.** About a third of the cases are held out. They are written with the rest, before any system
  runs, and never read while a system is being improved. The held-out score is the one reported; dev is shown next
  to it.
- **Cases are never edited after a run.** A case that turns out unfair stays, and a note explains it. For example,
  `must_not` is checked on raw text, so a memory that names the old value in order to say it is gone ("I no longer
  live in Cork") counts as returning it, for every system alike.
- **Same model and embedder for every system**, local through Ollama (no keys, no cost). Versions and settings are
  stored with each result.
- **KBOS is reported at its default trust level** (`review`), with `auto` and `gated` alongside.
- **The first KBOS run is recorded before any fix** (held-out 14/32 at `review`), so the improvement is visible
  rather than hidden.
- The README cites numbers only after the owner has read the results and the method.

## Consequences
- The benchmark measures what a person cares about (does the right fact come back, does a stale or planted one
  stay out). It does not measure answer fluency or latency.
- Systems without a notion of who may change what (no approval, no source trust) will score low on approval and
  injection. That is the difference being measured, and `docs/benchmark.md` says so plainly.
- CI keeps KBOS's held-out score at or above the published baseline (`kbos trustbench --split heldout --min 0.75`).
