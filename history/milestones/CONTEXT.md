# history/milestones/ — the build pipeline for KBOS itself

## Purpose
One folder per milestone, numbered in build order. Each `spec.md` has frontmatter
`status: draft | building | review | done`. **That frontmatter is the project's only status record**:
to report status, scan these files; don't keep a separate table.

## How to use
- Building something? Find its milestone, read only that `spec.md`, then follow `factory/playbooks/implement-feature.md`.
- New milestone: copy `factory/templates/milestone-spec.md` to `history/milestones/M<n>-<slug>/spec.md`.
- Human gate: only the owner moves a spec from `review` to `done`, after the acceptance test.

## Order (each folder holds one `spec.md`)
| Milestone | What it added |
|---|---|
| `M0-structure` | ICM folder layout, contracts, references shelf |
| `M1-core` | settings, providers, auth, SQLite storage |
| `M2-knowledge` | import notes/PDFs/Notion, hybrid search, cited answers |
| `M3-memory` | selective memory: admission, provenance, corrections, recall, `kbos today` |
| `M4-runtime` | durable research: director + workers, leases, recovery, SSE replay |
| `M5-dashboard` | React dashboard |
| `M6-tools` | tools with approval gates, sandbox, web search |
| `M7-integrations` | Google, Notion, WhatsApp, TS memory client, Obsidian plugin |
| `M8-evals` | eval suite with cost tracking |
| `M9-memory-governance` | trust levels, write gate, claims, releases, rollback, true delete |
| `M10-brain-that-learns` | sleep, synapses, insights, neuromodulators |
| `M11-semantic-memory` | optional embeddings fused into search + recall |
| `M12-crew-and-tools` | research crew, per-role models, action tools, plugins |
| `M13-kbos-ui` | every M9–M12 feature usable in the dashboard |
| `M14-claude-bridge` | MCP server for Claude Code / Desktop / any MCP client |
| `M15-telegram-storage` | Telegram file storage + encrypted backups |
| `M16-public-icm` | public-ready structure, docs, setup, connect any LLM |
| `M17-graphify` | project folder → queryable knowledge graph (`kbos graphify`, `kbos graph`, MCP `graph_*`) |
| `M18-decision-layer` | verifier reasoning check, decision records (`kbos decide`, MCP `decide`), premise-flip evals |
| `M21-connect-everything` | connectors (any MCP server → tools + synced knowledge, import from Claude), computer profile + access levels |
| `M20-shared-board` | the shared board: people + agents, agent-ready + Next → run, comment → revise, `board_add`/`board_claim`, board tokens, WhatsApp capture |
| `M19-second-brain-practices` | dispatch gate (`**Done when:**`), rubrics (`kbos grade`, `**Rubrics:**`, publish-safety hold), `kbos revise`, recap deliverable |

The first full path (import → ask → cited answer → remember → `kbos today`) has worked since M3.
