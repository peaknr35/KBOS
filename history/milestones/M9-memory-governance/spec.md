---
id: M9
title: Memory governance (from an earlier prototype)
status: review
updated: 2026-10-25
---
# M9 — Memory governance

## Goal
Memories carry who wrote them (trust), the write gate refuses temporary notes, questions and injected worker writes,
and a semantic layer of **claims** (>= 2 independent memories agree) is published as versioned, roll-back-able releases
that recall and answers read. Forgetting with purge really deletes everything derived from a memory.

## Deliverables
- `storage/migrations/0005_governance.sql` (trust, tags, project, associations, insights, claims, releases)
- `memory/policy.py` (`trust_for`, `gate`), `memory/__init__.py` (trust on write, `set_trust`, `build_claims`, purge cascade)
- `memory/claims.py`, `api/routes_claims.py` (`/api/claims`, `/api/releases`, `/api/insights`, `/api/memory-trust`)
- CLI `kbos claims | release | trust`

## Acceptance test
`pytest tests/unit/memory/test_claims.py`: 2 agreeing memories → approved claim → release v1; unchanged rebuild is a no-op;
a grown cluster → revision + v2; rollback → v1; one worker can't vouch for itself; contradiction keeps both + insight;
purge removes claim and redacts releases.

## Human check
UI (Memory → Claims / Releases, trust badges) lands in M13.
