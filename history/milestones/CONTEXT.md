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
| `M56-temporal-memory` | Temporal memory: one current value per single-value fact with dated history, `--as-of` recall, contradictions labelled DISPUTED, someone else's words and standing instructions wait for you, `kbos memory review` |
| `M57-proof` | Proof: approved answers (given again until their sources change), time saved timed by a person, the same model with vs without KBOS, the memory trust ladder |
| `M58-troubleshooting` | Guided troubleshooting: playbooks of checks and causes; the cheapest useful check next; a cause named only when one is left and confirmed; contradictions stop; no fix called proven |
| `M59-memory-upgrades` | A rolling summary keeps long chats' thread; recall can weigh freshness by kind and past help (`recency_decay`, off until measured) |
| `M60-trust-you-can-check` | Memory you can audit: sources link to where they came from, edit & keep / reject in Review, "Still true?" for old facts, how each answer was made, export and import, trust health, a plain privacy notice, MCP first |
| `M65-notes-to-features` | from the owner's notes: access that ends (grants for one job), the launch check (49 items, fix prompts), the privacy statement and erasing one person; faster voice skipped for the feature freeze |
| `M66-proving-it-learns` | proving it learns: scoped exceptions, claims that keep them, the learning bake-off, the session-start brief and Claude Code hook, standing questions, the comparison with a KBOS row |
| `M67-ari-ideas` | five borrowed ideas (freeze exception): the reasoning gate, context packs with needles and routing by task shape, stages that go stale, counterfactual memories from council, the session observer (log-only first) |
| `M68-context-capsules` | context capsules (freeze exception): a receipt ID for every Claude Code answer, saved context with an ID any AI can load, versions, labels, shares, CTP export, the portability vs paste test |
| `M69-accountable-work` | proposed, not built (gated on one outside pilot): work receipts bound to the artifact hash, an append-only human review ledger, earned-trust routing and budget ceilings worked out fresh from the current record; no money, tokens or keys |
| `M70-business-state` | proposed, not built (gated on the first outside pilot): flag blockers that are already done (never moves the card), a capped brain-dump inbox routed in the weekly review, and big facts (budget, stage, hours) checked before big advice |
| `M71-change-guard` | proposed, not built (gated on the hand test in its folder): before an AI edits, tell it the folder rules, decisions and tests the change touches; after, tell the owner what moved. Reuses graph impact, CONTEXT invariants, decisions and the harness hooks |
| `M72-learn-from-loss` | proposed, not built (gated on 20+ owner questions with right answers and a baseline loss): learn a handful of ranking knobs from a visible loss, nudge-test style, with old feedback fading; never facts or trust. Audit through micrograd in its folder |
| `M73-personal-world` | built: guard hooks in every tool with a documented hook, people / meetings / what's owed with per-company workspaces, who, save-now-process-later, the daily summary, transcripts and email drafts, workspaces and the command manual (parts 3–6 ahead of their gates): people, organisations, meetings and actions as typed data, recall by name, guard hooks, save-now-process-later, a daily summary rewrite, inbox and transcripts, workspaces; learned from Glitch, built KBOS's way (the database stays the truth) |
| `M75-icm-on-ingest` | built: every ingested folder gets an ICM map (roles, router, folder guides) and documents carry their role; moves only on the owner's word, one folder group at a time, with undo |
| `M74-bug-sweep` | built and merged: fix 24 reproduced bugs (guard path tricks, memory correct() skipping checks, AI-added lessons going live, Unicode recall, CLI tracebacks...), each behind a test that fails first; four builders and a fresh QA |
| `M64-local-and-launch` | privacy local really means local (named exceptions, every connection in the notice), the 60-second demo script, a PyPI build that works without the repo, a keeps-everything baseline in the benchmark |
| `M63-this-phone` | Your iPhone through Apple Shortcuts: off / capture / sync (one Notes folder, one Reminders list, 7 days of calendar) / act (suggested reminders, asked first) |
| `M62-hardening` | Optional encryption at rest (SQLCipher), tree-sitter optional, check_icm without git, dashboard in five sections with Proof, dashboard tests |
| `M61-trust-benchmark` | One test set for KBOS, Mem0 and Letta (recall, stale, injection, approval), held-out score reported; `review` now applies your stated changes and holds everything from others |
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

## Work here (the contract)
- **Load:** this file, then the one milestone's `spec.md` the task names (never all of them). If the task is in a subfolder (`M0-structure/`, `M1-core/`, `M10-brain-that-learns/`, `M11-semantic-memory/`, `M12-crew-and-tools/`…), read that folder's guide next and stop reading here.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. A new milestone: copy `factory/templates/milestone-spec.md` to `M<N>-<slug>/spec.md` and add its row here.
    2. `status:` in the spec's frontmatter is the only status record; only the owner moves `review` to `done`.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** one spec (and its row in this guide).
- **Human check:** The owner reads the spec's first screen: what it does for them, what is out, and how it is verified.
