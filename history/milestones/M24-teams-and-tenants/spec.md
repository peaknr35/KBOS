---
id: M24
title: Teams and clients (per-person identity, tenant databases, several processes, read replicas)
status: proposed
updated: 2026-10-28
---
# M24 — Teams and clients

**Design only. Nothing here is built until the owner approves it.** Decision record:
`docs/decisions/0005-teams-and-tenants.md`.

## Goal
Let a business, small or big, run KBOS for several separate teams or clients:

- 2–20 people per team share one server;
- each person keeps private memory;
- team knowledge is shared;
- each team or client is isolated in its own database.

Personal mode keeps working exactly as today.

## 1. Model: tenant → people
| Thing | Where | Notes |
|---|---|---|
| Tenant (a business, team or client) | `data/tenants/<tenant>/kbos.sqlite` + its own `sources/`, `runs/`, `wiki/` | the shard; one backup / restore / delete each |
| Control database | `data/control.sqlite` | `tenants`, `people`, `memberships(tenant, person, role)`, `tokens(hash, person, created, last_used, revoked)` |
| Roles | `owner` · `admin` · `member` · `viewer` | owner/admin: people, connectors, settings · member: chat, remember, runs, board · viewer: read and ask, no writes |
| Personal mode | tenant `personal`, one owner | today's `data/kbos.sqlite` is moved into it; `KBOS_API_TOKEN` stays the owner's token |

The control database grows out of what exists:
- `people` (migration 0014: role, token_hash, active);
- `board.issue_token / by_token / revoke` (`app/src/kbos/board/__init__.py`).

A person can belong to several tenants, like a consultant working for two clients.

## 2. A person behind every call
- **Auth.**
  - `Caller` (`api/auth.py`) gains `tenant`, `person_id` and `role`.
  - A bearer token resolves through the control database, and the route checks the role.
  - Board-only person tokens become normal person tokens.
  - Later, an OIDC login (Google, Microsoft) issues the same kind of token, so nothing downstream changes.
- **Carrying it.**
  - A contextvar `identity` is set by the auth dependency, like `observability.request_id`.
  - `Services` is resolved per tenant (an LRU of open tenant `Services`, closed when idle).
  - Background tasks store `person_id` on the run, and the worker restores the identity before every step.
- **Into tools and connectors.**
  - `tools/` and `connectors/` read the identity: every call event records `person_id`, and approvals go to that
    person (or an admin).
  - Connector credentials are `per_person` (mail, calendar) or `per_tenant` (a shared CRM).
  - The connector config says which; the `.env` names get a person suffix.
- **Into MCP.** HTTP `/mcp` (`mcp/__init__.py`) accepts person tokens. Board tools use the authenticated person, not
  the free-text `author`.
- **Into memory.**
  - `remember` stores `owner_id`.
  - `recall` filters `owner_id = me OR visibility = 'team'`.
  - The answer-cache key (`knowledge/cache.py`) includes the person.

Tables that gain `owner_id` (and `visibility` where shown):

| Table | owner_id | visibility |
|---|---|---|
| conversations (messages inherit) | ✓ | private |
| memories (+ memories_fts, memory_embeddings, associations, memory_sources) | ✓ | private \| team |
| decisions | ✓ | private \| team |
| claims / insights / releases | — | team (per tenant) |
| runs, tasks, approvals, artifacts, events | ✓ (who started it) | team-readable |
| board cards / comments | already `created_by` / `author_id` | team |
| documents / chunks | ✓ (who imported) | team by default; `private` for a personal upload |
| answer_cache | key includes person | — |

## 3. Private memory, shared team knowledge
- What you say is remembered as **private** by default. "Share with the team" (or a team scope) makes it **team**.
  An admin can set the default per tenant.
- Recall reads your private memories plus the team ones. Synapses only link memories you can both read.
- Claims are team knowledge: promoting one needs a high-trust source from a person in that tenant (today's
  `_has_your_voice` becomes "a person's voice").
- `scope` (`global | project:<p> | client:<c>`) stays a **topic filter** inside a tenant. Access control is
  `tenant` + `owner_id` + `visibility`, never scope.

## 4. Several processes behind a load balancer (one host)
| In-process today | Breaks with 2+ processes because | Fix |
|---|---|---|
| rate limiter buckets (`api/ratelimit.py`) | each process has its own budget | a `rate_buckets` table in the control DB (one `UPDATE … RETURNING` per request), or the per-process budget divided by the process count |
| spent signed links (`api/auth.py` `_used_links`) | a link could be reused on another process | a `spent_links(sig, expires)` table |
| search caches `_maps` / `_pools`, term counts (`knowledge/search.py`) | stale in other processes after an ingest | keep them per process; check a `library_version` stamp (already in `knowledge/cache.state_version`) before use; term counts are already on disk |
| snapshots (`api/snapshot.py`) | `invalidate()` is local | the same version stamp |
| embedded worker, storage loop, sleep loop (`api/app.py` lifespan) | N copies would run | one leader per tenant: a `leases(name, owner, expires)` row renewed on heartbeat, the pattern of `runtime/scheduler.claim_next` |
| job lock (`jobs.py`, a pid file) | pids are per host | a lease row |

Already fine:
- SSE polls the `events` table (`routes_brain.py`, `routes_runs.py`);
- task leases are in SQLite;
- the answer cache is in SQLite.

**Deploy:**
- `compose.yaml` gets `caddy` (TLS + round-robin) in front of N `kbos serve` processes and one `kbos worker`, all
  mounting `data/`. No sticky sessions are needed.
- SQLite WAL with one writer at a time is fine for 20 people. The trigger to move on is write waits over 1 s at p95,
  visible in `/metrics`.

## 5. Read replicas and failover
- Litestream streams each tenant DB (and the control DB) continuously to a second disk or S3-compatible storage.
- A read-only copy serves heavy reports and dashboard counts, so they never queue behind writes.
- Restore = `litestream restore`, measured in minutes. This sits alongside the existing encrypted Telegram snapshots,
  not instead of them.
- No hot standby: the trigger is a team that can't wait the restore time.

## 6. Not in M24 (triggers)
- A second host, or Cloud Run with the full system: Postgres + pgvector (schema per tenant), object storage for files,
  workers on several hosts (`ops/deploy/cloudrun.md`). Trigger: one host can't hold the tenants, or high-availability
  is required.
- Per-tenant billing and quotas beyond `[budget]`. Trigger: a paying client.

## 7. Phases (each its own milestone, tests and eval cases)
| Phase | Builds | Acceptance test | Size |
|---|---|---|---|
| M24a | control DB, people, memberships, tokens, roles, identity contextvar, person in usage/tool events, MCP person tokens, `kbos people add/list/revoke` | a viewer can't write; every tool call event has `person_id`; an old owner token still works | M |
| M24b | `owner_id` / `visibility` columns + migration, recall/remember/claims/cache by person, "share with team" in the dashboard | **eval: person B can never recall person A's private memory**; team memories reach both | M |
| M24c | tenant databases, `Services` per tenant, tenant routing in auth, `kbos tenant create/list/export/delete`, move of today's DB to `personal` | **eval: tenant B can't search tenant A's documents**; deleting a tenant removes its folder only | L |
| M24d | leases for loops and jobs, shared rate limits, spent-link table, version stamps, Caddy + N processes in compose | 3 processes: one sleep loop runs, limits hold across processes, SSE works through the balancer | M |
| M24e | Litestream per tenant, read-only report connection, restore runbook | restore drill: kill the DB, restore, the evals pass | S |

M24a → b → c is the order (identity before visibility before tenants). d and e can follow in either order.

## Risks
- **Moving a 12.8 GB personal DB:** a file move, not a copy. Check free space; keep the old path working until `kbos
  doctor` confirms.
- **Per-tenant search caches:** RAM per open tenant (about 1 byte per passage). An LRU closes idle tenants.
- **Connector credentials per person:** more `.env` entries. A secrets file per tenant (still never committed) is the
  likely shape.
- **Prompt injection across people:** a team document can now reach another person's chat. It is the same fence as
  today: evidence is data, actions need the acting person's approval.

## Done when
The owner approves this spec (set `status: accepted` here and in ADR 0005). Then M24a starts.
