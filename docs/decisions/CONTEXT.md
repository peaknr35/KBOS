# docs/decisions/ — architecture decision records

One file per decision: `NNNN-short-title.md` with frontmatter `id, status (proposed|accepted|superseded), date`.
Sections: Context · Decision · Consequences. Never edit an accepted ADR's decision — write a new one that
supersedes it and set the old one's `status: superseded`.

| ADR | Decision |
|---|---|
| 0001 | Small durable runtime organized with ICM; director + 3 workers; SQLite source of truth |
| 0002 | Providers over raw HTTP (httpx), two wire formats; no vendor SDKs |
| 0003 | Personal vs public (BYOK) modes; public mode is stateless |
| 0004 | Jev "Judge" subagent makes narrow calibrated decisions; LLMs keep the writing |
| 0005 | (proposed) Teams and clients: one SQLite database per tenant, a person behind every call, several processes + read replicas on one host |
| 0009 | The trust benchmark: one system-neutral test set, graded by code, held-out score reported, cases never edited after a run |
| 0006 | Memory as an explicit cognitive loop: one folder per kind of memory, append-only episodes, outcome-gated learning, abstaining recall, lessons need evidence + a test + approval, failure attribution, training last |
| 0010 | KBOS Slim Core: crew, council, board, loop, wiki, voice, brain, graph, Context Lab, WhatsApp, Telegram are add-ons, off by default, frozen until 2027-01-30 |
