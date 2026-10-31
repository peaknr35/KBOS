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
| `M25-council-and-specialists` | council (seats argue, the Chair scores the verdict), specialist catalog (`kbos agents import`, `[role @slug]`), provider fallback + Retry all failed |
| `M26-teams-and-updates` | team templates (saved swarms with seat models and deliverable files), scheduled teams, mission control (roster, Inbox, router line), `kbos update` + VERSION + CHANGELOG + What's new |
| `M30-adapter-lab` | the learning ladder's last rung: eligibility checks, behaviour-only dataset, QLoRA prep for your training env, compare / release / rollback in Ollama |
| `M31-business-vocabulary` | official terms with synonyms, ArchiMate types and named relations per scope; tagging on import, proposals with why, synonym search, wiki names, MCP `vocabulary`, the vocabulary graph |
| `M32-memory-fits-the-question` | history intent, admissibility (scope, dates, superseded, lesson conditions) with reasons in the trace, evidence composition + missing terms, wiki echo |
| `M33-phone-polish` | QR pairing (no token), quick capture + share target, Shortcuts recipes; the M29 aliases removed |
| `M35-unknowns` | research that ends in a decision: each unknown names its decision, evidence, cheapest test and time limit; ≤5 open; answering settles the decision and adds the next step to the board; overdue on Today |
| `M36-business-blueprint` | the business-blueprint team (interview, two designs, critic, decisions, three slices on the board), `kbos blueprint import` → draft decisions + unknowns, portable templates |
| `M37-capture-and-recall` | finished work → one searchable work record (deliverable in collection `work`, rubric verdicts stored); the next similar task sees how it went |
| `M38-promote-and-reflect` | skills from 3 independent successes (approved before use), an owner model you approve with evidence and an append-only log, rubric health |
| `M39-fast-and-safe` | the Rust lesson applied: real token counts (tiktoken), a compiler gate for agent-written code, `kbos bench` (Python isn't the bottleneck; the USB drive is) |
| `M40-brain-of-brains` | every folder a brain built like the big one: event scopes, the brain tree, scoped stats / items / stream, dots that dive into child brains, the phone's brain map |
| `M41-senses-and-nerves` | each brain's five senses and 30-day learning, nerves between brains, scoped insights, optional local background thinking |
| `M42-spec-pipeline` | Spec Kit + Taskmaster + Superpowers: `kbos spec` stages, task graph on the board, `board next` |
| `M43-security-crew` | Trail of Bits + Strix: `kbos secure audit` (rules, variants, triage) and a local-only GET probe |
| `M44-simplicity-and-design` | Ponytail + UI UX Pro Max: the coder's ladder, the debt ledger, the design gate |
| `M45-impact-symbols-seats` | Understand-Anything + Serena + gstack: `graph impact`, `find_symbol`, `council --ship` |
| `M46-calm-assistant` | Home speaks first (focus, what waits on you, today's loop); the brain a quiet presence you open at `/brain`; calm tokens, ≥ 11px text, keyboard rows, a CSP |
| `M47-speaks-up` | KBOS speaks up on its own: promises coming due, work waiting on you, meeting prep, patterns; volume, quiet hours, tiers, learns from your answers |
| `M48-voice` | Talk to KBOS: dashboard mic, Telegram voice notes, a wake word; a versioned task ledger so corrections replace work and stale results are never spoken; local speech |
| `M50-cache-and-value` | stable prompt prefix first + provider caching, cached tokens and $ saved, the model value scoreboard (pass rate per $, output tokens per task) |
| `M51-code-mode` | find_tools by need (connector and plugin tools finally reach agents), run_tool_script in the sandbox through a guarded gateway |
| `M52-prompt-evals-small-models` | per-prompt-group scores and gate, the decision log with outcomes, small models promoted only with proof |
| `M54-safety-nets` | Safety nets: a mistake log that turns repeats into rules, `kbos review` that fails closed, client data stays local, model licenses checked |
| `M55-next-yes` | Next yes: setup is an interview that configures KBOS from your answers; every install gets a proof folder, `kbos acceptance` measures your own questions, `kbos pitch` drafts a pitch from claims you can back up |
| `M53-architecture-map` | `kbos architecture`: the parts, their links, and the recorded reason for each |
| `M34-context-lab` | Context Lab: the same graded questions under different context strategies (all, selected, summary, KBOS's search, ± ICM folder) and perturbations; code grading; the competition and client-audit suites |
| `M29-cognitive-loop` | memory restructured by type (working / episodic / semantic / procedural / metamemory), append-only episodes, 👍 / 👎 feedback, outcome-gated learning, abstaining recall, lessons need evidence + a test, failure attribution, memory evals, the loop as stage contracts |
| `M28-notebooklm-station` | NotebookLM as a connector (allowlist, vouched read-only tools, notebooks → sources sync, ask, Studio into the vault), the Station view (rooms = seats, hallways = handoffs, placed tools = seat grants) |
| `M27-pocket-loop-lessons` | Pocket Mission Control (Tailscale phone door, PWA, Telegram alerts + replies), the KBOS Loop (builder → separate judge /100 → loop), saved lessons + objectives, the Agent Daily Log |
| `M24-teams-and-tenants` | (proposed, design only) per-person identity in every call, private/team memory, one database per tenant, several processes behind a load balancer, read replicas |
| `M23-production-readiness` | company-assistant + system-design audit: eval gate in CI, model router, answer cache, assistant profile, PII masking, request ids, `/metrics`, log file, rate limits, search warm-up, vector guard |
| `M22-trustworthy-memory` | claims need your voice, learn from use not retrieval, synapse decay, faster sleep, scopes, multilingual admission, atomic writes, process-tree timeouts, signed links |
| `M21-connect-everything` | connectors (any MCP server → tools + synced knowledge, import from Claude), computer profile + access levels |
| `M20-shared-board` | the shared board: people + agents, agent-ready + Next → run, comment → revise, `board_add`/`board_claim`, board tokens, WhatsApp capture |
| `M19-second-brain-practices` | dispatch gate (`**Done when:**`), rubrics (`kbos grade`, `**Rubrics:**`, publish-safety hold), `kbos revise`, recap deliverable |

The first full path (import → ask → cited answer → remember → `kbos today`) has worked since M3.
