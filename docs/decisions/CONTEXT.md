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
