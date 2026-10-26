---
id: 0001
status: accepted
date: 2026-10-24
---
# 0001 — A small durable workflow engine, organized with ICM

## Context
KBOS needs chat, deep research, long-running multi-step work, memory, and a dashboard.
The tempting design is a swarm of agents sharing one huge conversation. That is expensive,
hard to debug, and leaks context between steps.

## Decision
1. **One director + three worker roles** (researcher, writer, verifier). Personas are *configuration*
   (`factory/config/agents/*.yaml`: instructions, allowed tools, model, output schema, retrieval profile), not new orchestrators.
2. **ICM describes, Python enforces.**

   | ICM (markdown/yaml) | Python |
   |---|---|
   | What each stage does | Which stage may run next |
   | Which context a worker needs | Which files/tools it can actually touch |
   | What output it should produce | JSON-schema validation + checkpoint |
   | Where humans review | Approval gates, authorization |
   | How to inspect work | Recovery, retries, cancel, event history |
3. **Fresh context per call.** Every model call gets a compiled *context manifest*
   (instruction files + input artifacts + memory ids + allowed tools + token budget), persisted with hashes.
   Never an accumulated cross-worker conversation.
4. **SQLite is the source of truth** for runs, tasks, events, memory, knowledge. A separate worker process claims tasks
   with leases; HTTP requests never own long work.
5. Research findings adopted (see `docs/references/papers.md`):
   - Harness the Memory → retrieval profile differs for answering (broad evidence) vs acting (task + constraints + few skills).
   - MemCompile → search representation ≠ presentation; models get a bounded **evidence packet**, never raw top hits.
   - Memory Echo → provenance on every memory; repetition never raises confidence; newer ≠ automatically correct.
6. "Learning" = better stored preferences and approved skill versions. No weight training, no self-rewriting instructions.

## Consequences
- More explicit plumbing (manifests, events) — but every step is inspectable and replayable.
- ICM loses for high-concurrency serving; KBOS is single-user first. Public BYOK mode is stateless.
- Cloud Run cannot host the SQLite system durably (see `ops/deploy/cloudrun.md`).
