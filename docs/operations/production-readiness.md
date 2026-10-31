# Production readiness: KBOS against the company-AI and system-design checklists

An audit of KBOS against four common checklists:

1. building a company assistant (prompt, RAG, tools, RBAC, guardrails, cache, router, observability, evals);
2. system design 101;
3. backend 101;
4. the five ways to scale a database.

The rule used throughout: **find the real bottleneck, apply the smallest fix, stop.** Anything not needed yet still
gets a named trigger, meaning the symptom that would make it worth doing.

Status legend: **have** = built and tested · **partial** = part of it · **new** = added in M23 · **not yet** = not
needed at one owner on one machine, with its trigger.

## 1. A company assistant

| Concept | Status | Where | Trigger for the next step |
|---|---|---|---|
| System prompt / brand voice | **new** `[assistant]` name, organization, voice, topics, never_recommend, extra_rules; reaches chat and run writers | `privacy.profile_block`, `context/compiler.py` | — |
| "Never recommend a competitor" | **new** deterministic `policy_flags` on every answer (logged, counted, never silently rewritten) + eval `profile-no-competitor` | `privacy.policy_flags` | flags show up in `kbos eval` or the ledger → tighten the profile |
| Answers from the source, not memory ("$50, not $500") | **have** evidence packets, citations, abstain; eval `profile-quotes-policy` | `knowledge/evidence.py` | — |
| RAG | **have** chunks → FTS5 BM25 + reciprocal-rank fusion, optional embeddings | `knowledge/search.py` | — |
| Vector search at scale | **partial** brute-force matrix in RAM; **new** guard in `kbos doctor` and `kbos embed` | `providers/embeddings.vector_guard` | the matrix would pass ¼ of RAM (≈ 500k–1M passages on 16 GB) → an ANN index (sqlite-vec / HNSW) |
| Tools via MCP | **have** MCP server + client connectors, approvals | `mcp/`, `connectors/` | — |
| RBAC + identity in every tool call | **partial** one owner token; board tokens scoped per person; connectors act as the owner | `api/auth.py` | a second human user → per-user identities passed into tool calls (team edition) |
| Prompt-injection guardrails | **have** evidence fenced as data, injection flags, approvals before any action, deny-lists | `evidence.py`, `judge/`, `computer/actions.py` | — |
| PII masking | **new** `[privacy] mask_pii = "cloud"`: emails, phones, IBANs, cards and IDs become placeholders before a cloud model, restored locally; local models are untouched | `privacy.Masker` | a regulated customer → add their ID formats to `PATTERNS` |
| Answer cache | **new** keyed by question + library/memory/claims version + model + profile; self-invalidating; `kbos cache stats|clear` | `knowledge/cache.py` | — |
| Model router | **new** `[models] cheap`: short factual questions with strong evidence go to the cheap model; reasoning, follow-ups and weak evidence stay big; the reason is in the ledger | `knowledge/router.py` | cheap-model answers fail evals → narrow the rule |
| Traces | **have** every run step, tool and model call is an event; **new** one request id per HTTP request, in usage events and log lines | `observability.py` | — |
| Prompt logs | **new** opt-in `[observability] keep_prompts_days`: the exact redacted prompt per answer, pruned by `kbos maintenance` | `observability.capture_prompt` | — |
| Evals before every change | **new** CI runs `kbos eval run --provider stub --strict`; `kbos eval gate` compares with a baseline; `kbos doctor` warns when prompts changed since the last passing run | `evals/runner.py`, `.github/workflows/ci.yml` | — |

The "Friday prompt tweak" failure is covered three ways:

- each eval run stores a fingerprint of every prompt that shapes behaviour (chat system prompt, personas, rubrics,
  workflows, contracts, assistant profile);
- `kbos doctor` flags a change that hasn't been evaluated;
- CI fails the change.

## 2–3. System design and backend

| Concept | Status | Why / trigger |
|---|---|---|
| Monolith | **have, and right** | one owner, one process. Split a service out only when one part needs to scale or deploy on its own |
| API server | **have** FastAPI | — |
| Database | **have** SQLite WAL | see section 4 |
| Cache | **new** answer cache; **have** in-process snapshots for slow dashboard counts | — |
| Queue + workers | **have** tasks table with leases, heartbeats, checkpoints, retries | many workers on many machines → a broker (Redis/SQS) |
| Real-time push | **have** Server-Sent Events | two-way live editing → WebSockets |
| Rate limiting | **new** token bucket per caller: `[server] rate_per_min` and `heavy_per_min` for model-backed routes; 429 + `Retry-After`; health checks exempt; stricter in public mode | several processes → move buckets to Redis |
| Metrics | **new** `GET /metrics` (owner token, Prometheus text): requests, errors, p50/p95, model calls/tokens/cost by role, queue depth, cache hit rate, router share, sleep time | — |
| Logs | **new** `data/logs/kbos.log`: JSON lines, 10 MB × 5, redacted, with request ids | — |
| Containers | **have** Dockerfile, compose, Cloud Run guide | — |
| Load balancer, horizontal scale-out | **not yet** | more than one server process → a load balancer, plus moving rate limits and cache to shared storage |
| CDN | **not yet** | the dashboard is a few hundred KB served locally |
| Pub/sub | **not yet** | other systems subscribe to KBOS events → publish the events table to a topic |
| Failover / hot standby | **partial** encrypted off-machine backups and nightly snapshots | a team depends on it during work hours → a standby restored from the snapshots |
| Consistency | **have** one writer (SQLite) = strong consistency | replicas would make reads eventually consistent |

## 4. Scaling the database (in order)

| Step | Status | Evidence |
|---|---|---|
| 1. Index | **have** covering indexes for search, collections and events (migrations 0010–0012). The events type/time scan stays well under a second at hundreds of thousands of rows | trigger: that scan passes 1 s → an `(type, created_at)` index |
| 2. Scale up | **have** one machine; WAL; `busy_timeout` | — |
| 3. Read replica | **not yet** | reads queue behind writes with many users → Litestream / Postgres replica |
| 4. Cache | **new** answer cache (above) | — |
| 5. Shard | **not yet** | one team's data can't fit or write on one machine → per-team databases (KBOS already keeps one DB per deployment) |

### The real bottleneck: cold full-text search
Timed stage by stage on a multi-million-passage library on a slow disk:

- A warm chat answer takes **8–19 s**: about 3 s of judge routing, the search, then 2–4 s for the model's first token.
- A cached repeat takes **0.4 s** at $0.
- Some fresh questions spent **4–6 minutes** in the search step, and the same questions ran in seconds afterwards.

The cost is disk reads, not CPU or SQL. Search now logs its stage timings to `data/logs/kbos.log` whenever it takes
over 2 s, and the logs showed where the time went. Before ranking, search counts how many passages hold each term,
so it can drop words that are in more than 25 % of them. That count reads the term's whole posting list, and it was
kept only in memory, so every restart counted every term again from disk. One first question after a restart spent
**19.8 s of a 21.9 s search** counting.

- **Fix (done):** the counts are saved next to the database (`data/cache/<db>-df.json`) and reused after a restart
  until the library grows by 20 %. The same question after a restart: search **under 2 s**, the whole answer
  **7.2 s** (it was 28.7 s). A word KBOS has never searched for is still counted once.

- **Also at start:** the server reads, in a background thread (`knowledge.search.warm`):
  - the collection map (a few seconds);
  - the full-text term index;
  - the passage-size table (tens of MB, read sequentially in seconds).
- **Opt-in:** `[cache] preload_fts = true` also reads every posting list once. That's the whole index, a few GB on a
  big library, taking minutes on a slow disk and filling the RAM cache.
- **Not done, deliberately:** `mmap_size` and a bigger page cache made no measurable difference once the OS cache was
  warm. An SSD does more than any setting.
- **Next, if first answers stay slow:** drop very common terms from the ranked query earlier (`search.COMMON`, now
  25 % of passages), measured with `ops/scripts/bench_search.py`. This changes ranking, so it gets its own change and
  benchmark.

## How this would grow into a company edition
1. Per-user identities: each person gets a token, and their identity goes into every tool call and recall scope.
2. Postgres + pgvector (or an ANN index) in place of SQLite + the brute-force vector matrix.
3. Several API processes behind a load balancer, with the cache, rate limits and the queue in Redis.
4. A metrics stack scraping `/metrics`, and log shipping from `data/logs/`.

Each step has its trigger above. None is needed for one owner on one machine.
