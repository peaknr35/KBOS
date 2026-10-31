---
id: 0005
status: proposed
date: 2026-10-28
---
# 0005 — Teams and clients: one database per tenant, a person behind every call

## Context
KBOS was built for one owner on one machine: one `KBOS_API_TOKEN`, one `data/kbos.sqlite`, one server process. A
business wants more:

- 2–20 people sharing one server;
- each person keeps private memory;
- team knowledge is shared;
- several separate teams or clients that must never see each other.

Today:
- no user id reaches tools, connectors or memory;
- the board's `people` table (migration 0014) is the only notion of a person;
- `scope` (`global|project:|client:`) filters by topic but is not an access boundary.

## Decision
1. **Tenant = one business, team or client = its own SQLite file** (`data/tenants/<tenant>/kbos.sqlite`). That's the
   sharding. Isolation comes from the file system, not from a `WHERE tenant=` that one forgotten query could skip.
   One tenant is one backup, one restore and one delete.
2. **A small control database** (`data/control.sqlite`) holds tenants, people, memberships
   (`owner|admin|member|viewer`) and token hashes. It replaces the per-database `people` table, which becomes a view
   for the board.
3. **Every request runs as a person.** The token resolves to `(tenant, person, role)`. A contextvar carries it into
   tools, connectors, memory, runs, the board and MCP, like `observability.request_id` does today. Every tool call,
   model call and approval records `person_id`.
4. **Memory visibility:** `private` (default for what a person says) or `team`. `scope` stays a topic filter.
   Documents and the wiki are team-shared.
5. **Several processes on one host** behind a load balancer. Shared state lives in the tenant database, as leases
   and small tables. Background loops run on one leader per tenant.
6. **A streamed read replica** (Litestream) per tenant, for reports and restore. No hot standby.
7. **Personal mode is unchanged:** one tenant called `personal`, one owner, today's file.

## Consequences
- A second server host needs Postgres (ADR to come when that trigger fires). This design stays on one host.
- Every table that holds what a person said or did gains `owner_id` / `visibility`. Recall and the answer-cache key
  gain the person.
- Connector credentials can be per person (each person connects their own mail), or per tenant (a shared CRM).
- Migration: today's database becomes tenant `personal` by moving the file, with no row rewrite.
- Plan and phases: `history/milestones/M24-teams-and-tenants/spec.md`.
