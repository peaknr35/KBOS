<img src="https://r2cdn.perplexity.ai/pplx-full-logo-primary-dark%402x.png" style="height:64px;margin-right:32px"/>

# Build me an app called KBOS (Knowledgebase operation system) that is my own personal advanced AI agent assistant system that helps me run Claude Code ( or any llm like gmeni, grok, kimi etc) like a director instead of doing everything myself. basically a "second brain" that I can host myself to keep my data private. It should remember useful things in a single SQLite database, like preferences, past conversations, and reusable skills, and only save memory when it decides something is worth keeping. It should be able to call tools for practical things like checking a calendar, making events, searching the web, and answering from stored data instead of making things up. It shouldn't be just one agent, but a whole framework of them that can work together to handle complex, long-running tasks. I want a simple workflow where I can turn a rough idea into a short spec, send that work to background workers, and watch their progress in a small local dashboard. please include a visible step by step turn loop, a live dashboard that shows what it is doing, and built in evals so I can test whether changes make it better. The core of it should be a dashboard/chat app where I can ask questions and get answers drawn from my personal knowledge base—my collection of PDFs, markdown notes from Obsidian, and even Notion pages. It should also be smart enough to search the web when my documents don't have the answer. The dashboard should show each worker, what it is doing, whether it is blocked or done, and any questions it needs answered. For the AI model (It should support running local, private models like Llama 3 but also let me connect to powerful APIs like GPT or Claude.), I want it to be flexible. For example, I should be able to give it a high-level goal like "research the current state of quantum computing and write a summary report," and the system should be able to figure out the steps, use tools, browse the web, and produce the final document. I also want a way to keep notes and decisions between sessions so I can pick up later without losing context, plus a command or screen to recall recent memory and start the day with open threads and a suggested focus. It should have a web interface for me to interact with it and a safe sandbox environment where it can write and run code. I need to access this from multiple places, so a clean web UI is a must, but an integration for WhatsApp and a plugin for Obsidian would be fantastic. Let's also add the ability to create custom 'agents' with specific personas for different research tasks. The whole thing should be built in Python and be easy to deploy with Docker. The system needs to have memory so it can learn from past tasks. Include the install flow, the local memory storage, and the main commands for brainstorm, dispatch, monitor, remember, and recall. If anything is unclear, look up current docs online first and then build it in a clean, working way. The system needs to have memory so it can learn from past tasks. Please build this out using the recommended Docker setup. The backend is Python and there's a frontend too. Once it's running, point me to the config file so I can add my API keys for various models like GPT-4 or Gemini. for the backend Build me a FastAPI backend for a deep research that can take a user question, do a real research workflow, and stream the progress back live while it works. I want it to support OpenAI, Anthropic, and Kimi K2, with the user able to send their own API key since its mine it should storing anything and everything on the server. but for GitHub or people who wants my KBSO then with the user able to send their own API key instead of storing anything on the server. It should have a simple health check endpoint, a research streaming endpoint, and clear status updates like planning, researching, and final report. Make it container ready so I can run it locally with Docker and deploy it to Cloud Run later. Please keep the code organized, add basic request validation, logging, and tests for the model connections and auth flow. If you need to check the latest docs for any model or deployment detail, go ahead and look them up online. before building anything i need you tom use /icm-architect and the playbook, etc to using that and this is a mess can you help create structure/ reorganize this project in logical file structure for both in llm and a human make possible to both put in logic data so that its each folder has icm strutrure explain everything inside. lets say it went the i want to go reorginize this so that everything inside can expain every file/folder does with context and intructions etc. so that everything is running is smoothly and human and ai can understand the workflow/project better because i am going to be using this project i donrt all of my agents getting lost and me spending a lot money on tokens all because its strugerture correctly or completely losing train of thought etc. feels simple enough that I could understand the whole thing after reading the code for an afternoon. for the frontend Build me a polished dashboarded for the AI deep research tool. I want a chat like interface where a user can paste a question and watch the research happen live, with streaming updates that show the thinking process, progress stages, and sources as they come in. It should feel modern, clean, and responsive on mobile and desktop, a bit like Perplexity (perplexity computer) or OpenAI/claude thinking mode. Please include support for switching between a few models, and a compare mode where I can run the same prompt across multiple models and see the results and timing side by side. I also want a simple way for users to enter and save API keys in the browser, plus an option to import and export them. Make sure the app keeps research state when I move around the page, and add a nice export to Google Docs flow for the final report with sources formatted properly. If you need current API details, look up the latest docs online. for the memory an intelligent memory system advanced AI agent. The main goal is to give the AI long-term memory so it can have personalized conversations. It should remember user preferences, context from past chats, and just generally learn about the user over time. This way, the AI doesn't feel like it has amnesia every time we talk. I've heard this kind of system can be much more efficient, using fewer tokens to keep costs down while also responding faster. Please build this as a Python library with a simple API that I can integrate with different LLMs like the ones from OpenAI. It should also have a command-line tool so I can easily add or search for memories from my terminal. If there's a TypeScript or JavaScript version available, please set that up as well.

using the latest articles and using icm method how should i thing i build this **Build KBOS as a small, durable workflow engine with ICM-organized workspaces—not as a swarm of agents that all share one enormous conversation.** Start with one director, a few narrowly scoped workers, one SQLite database, and a dashboard that makes every handoff visible.

Your requirements describe a coherent product, but three different concerns are mixed together:

- **The product:** chat, research, personal knowledge, memory, dashboard.
- **The execution engine:** planning, workers, tools, approvals, recovery.
- **The development method:** how humans and coding agents understand and modify the repository.

Use ICM for the third concern and for defining research stages. Use ordinary Python code for durable execution, permissions, and concurrency.

## 1. Adapt ICM rather than treating folders as the entire runtime

The supplied ICM paper makes stage contracts, scoped inputs, and editable intermediate artifacts its central mechanisms. Those fit KBOS well. However, the paper explicitly excludes high-concurrency execution and complex automated branching from its strongest use cases. It also reports no controlled comparison demonstrating improved output quality from its staged loading.

For KBOS, the division should be:


| ICM defines | Python enforces |
| :-- | :-- |
| What each stage does | Which stage can run next |
| Which context a worker needs | Which files and tools it can actually access |
| What output it should produce | Output validation and checkpointing |
| Where humans review | Approval gates and authorization |
| How to inspect the work | Job recovery, retries, cancellation, event history |

**Folder boundaries describe separation; they do not enforce security or erase an existing conversation.** Give each worker a fresh, explicitly assembled context. Otherwise, a single long Claude Code session can accumulate the very context that ICM intends to exclude.

Also, `/icm-architect` is not a universal command available here. Define it as a project-specific coding-agent command backed by a versioned playbook. Its first action should be inspection and planning—not moving files.

## 2. What recent research changes about the design

Three recent papers give useful direction without requiring you to reproduce their full architectures.

**Use different memory retrieval policies for answering questions and taking actions.** [Harness the Memory](https://www.alphaxiv.org/abs/2608.15008) finds that memory designs perform differently across tasks; broader retrieval can help factual question answering while distracting agents during sequential action selection. My recommendation is therefore to give research workers evidence bundles, but give execution workers only the current task, relevant constraints, and a small set of applicable skills. [Memory Routing](https://www.alphaxiv.org/abs/2608.15008v1?page=2)

**Separate finding evidence from presenting evidence.** [MemCompile](https://www.alphaxiv.org/abs/2610.23313) distinguishes compact retrieval representations from the source-grounded context presented to the answering model. Apply that principle in KBOS: search using chunks, keywords, and embeddings; then assemble a bounded evidence packet containing source passages, dates, and citation identifiers. Do not simply paste the top search hits into the prompt. Its evaluation covers two conversational-memory benchmarks, so treat this as a design direction to test on your own documents. [Evidence Compilation](https://www.alphaxiv.org/abs/2610.23313v1?page=2) [Evaluation Scope](https://www.alphaxiv.org/abs/2610.23313v1?page=9)

**Do not let repeated summaries become independent evidence.** [Memory Echo](https://www.alphaxiv.org/abs/2610.17763) examines how repeated retrieval and write-back can amplify one historical claim. Store source ancestry, distinguish corrections from repetitions, and never increase confidence merely because several agents repeated the same statement. The paper also finds that filtering can hurt when reliable replacement evidence is missing—so “newest always wins” is not a sufficient correction policy. [Provenance](https://www.alphaxiv.org/abs/2610.17763v1?page=5) [Filtering Limits](https://www.alphaxiv.org/abs/2610.17763v1?page=8)

These findings support a simple starting point: **provenance, selective context, and measurable workflows before graph databases or self-modifying agents.**

## 3. Build three layers, with one clear owner for each responsibility

```mermaid
flowchart LR
    UI["Web dashboard and CLI"] --> API["FastAPI"]
    API --> DB["SQLite: durable state"]
    DB --> W["Worker process"]
    W --> C["Context compiler"]
    C --> M["Model adapters"]
    W --> T["Permissioned tools"]
    W --> A["Artifacts and evidence"]
    W --> DB
    DB --> E["Persisted progress events"]
    E --> UI
```


### Application layer

Use **FastAPI + a small React/TypeScript frontend**, with a Python CLI calling the same application services.

The dashboard needs five screens initially:

1. **Chat:** grounded answers with source links.
2. **Runs:** stage, worker, status, elapsed time, usage, and blockers.
3. **Knowledge:** imported documents and indexing status.
4. **Memory:** inspect, correct, pin, forget, and recall.
5. **Settings:** providers, privacy policy, permissions, and budgets.

Show observable execution—not a purported transcript of private model reasoning. Useful updates are “Searching your notes,” “Found conflicting dates,” “Waiting for approval,” and “Checking report citations.”

### Execution layer

Start with three worker roles:

- **Researcher:** gathers source-backed evidence.
- **Writer:** produces a report from admitted evidence.
- **Verifier:** checks citations, unsupported claims, and requirements.

The **director** creates a short spec and task graph. Python validates and schedules that graph. Workers should not independently spawn unlimited workers.

A persona is configuration: instructions, allowed tools, model preference, and output schema. It is not a separate orchestration implementation.

### Data layer

Use one SQLite database for durable structured state. Keep source PDFs and large generated artifacts in a persistent local directory, referenced by IDs and content hashes.

That gives you a single database without forcing every binary file into it.

## 4. Organize the repository for progressive understanding

Do not put five context layers in every directory. That would create a second documentation system larger than the codebase.

Put `CONTEXT.md` at **meaningful subsystem boundaries**, and use concise module docstrings inside them.

```text
kbos/
├── README.md                    # Install, quickstart, daily use
├── AGENTS.md                    # Shared instructions for coding agents
├── CLAUDE.md                    # Thin pointer to shared instructions
├── CONTEXT.md                   # Repository map and task routing
├── pyproject.toml               # Python package, CLI, dependencies
├── compose.yaml                 # Local deployment
├── .env.example                 # Secret variable names only
│
├── config/
│   ├── CONTEXT.md               # Configuration ownership and precedence
│   ├── settings.example.toml    # Non-secret defaults
│   ├── agents/                  # Personas and tool permissions
│   └── policies/                # Privacy, approvals, budgets
│
├── playbooks/
│   ├── icm-architect.md         # Inspect → propose → approve → migrate
│   ├── implement-feature.md     # Scoped feature-development workflow
│   └── recover-run.md           # Diagnose and resume failed runs
│
├── docs/
│   ├── CONTEXT.md               # Where to find design decisions
│   ├── architecture.md          # Components and dependency boundaries
│   ├── data-model.md            # Tables, ownership, retention
│   ├── security.md              # Threat model and trust boundaries
│   └── decisions/               # Short architectural decision records
│
├── src/kbos/
│   ├── CONTEXT.md               # Backend navigation and invariants
│   ├── api/                    # Auth, validation, HTTP, event streaming
│   ├── runtime/                # Scheduling, leases, checkpoints, events
│   ├── context/                # Stage-specific context assembly
│   ├── providers/              # Model adapters and capability checks
│   ├── knowledge/              # Import, chunk, search, evidence packets
│   ├── memory/                 # Selective write, recall, corrections
│   ├── tools/                  # Search, calendar, sandbox interfaces
│   ├── storage/                # SQLite access and migrations
│   └── cli/                    # brainstorm, dispatch, monitor, recall
│
├── web/
│   ├── CONTEXT.md               # Screens, state, streaming conventions
│   └── src/
│
├── workflows/
│   └── deep-research/
│       ├── CONTEXT.md           # Workflow routing
│       ├── workflow.yaml        # Machine-readable stage dependencies
│       ├── references/          # Stable research and citation rules
│       └── stages/
│           ├── 01_scope/
│           ├── 02_retrieve/
│           ├── 03_synthesize/
│           └── 04_verify/
│
├── evals/                      # Cases, grading rules, regression runner
├── tests/                      # Unit, integration, recovery, security
├── deploy/                     # Dockerfiles and deployment guidance
└── data/                       # Private, persistent, ignored by Git
    ├── kbos.sqlite
    ├── sources/
    └── runs/<run-id>/           # Per-run inputs and stage outputs
```

Each stage directory contains a `CONTEXT.md` and an output schema. **Actual run outputs belong under `data/runs/<run-id>/`, not inside the reusable workflow template.** This prevents concurrent runs from overwriting each other.

Each subsystem’s `CONTEXT.md` should answer:

> What do I own? Where do I start? What may I depend on? What must never happen here? Which tests prove a change works?

Maintain file maps at the subsystem level; do not manually duplicate every function signature.

## 5. Make the stage contract executable

A stage needs readable instructions and machine-validated boundaries.

For example, the retrieval stage contract should specify:

```markdown
# Stage: Retrieve evidence

## Purpose
Collect evidence for the approved research questions.

## Inputs
- Approved scope artifact for this run
- Research policy from references/
- Relevant knowledge-base evidence packets

## Tools
- knowledge.search
- web.search, only when privacy policy permits

## Outputs
- evidence.json, validated against the stage schema

## Stop conditions
- Required evidence collected
- Search budget exhausted
- Approval or clarification required

## Verification
- Every evidence item has a source ID and source passage
- Contradictions remain visible
- Missing evidence is explicitly recorded
```

Python enforces the permissions, budget, and schema. Markdown explains the work.

Record the workflow version, model identifier, input hashes, and context manifest for every stage. That makes comparisons and debugging possible.

## 6. Use a durable turn loop

The loop should be explicit:

**Load checkpoint → assemble scoped context → request next action → validate permissions → execute → record observation → checkpoint → continue, block, or finish.**

Distinguish two concepts:

- **Progress stage:** planning, researching, synthesizing, verifying.
- **Execution status:** queued, running, blocked, awaiting approval, completed, failed, canceled.

For long-running jobs:

- Workers claim jobs with transactional leases.
- Heartbeats detect abandoned work.
- Stage outputs are committed before dependent stages become runnable.
- External write operations use idempotency keys where supported.
- A browser disconnect does not cancel a run.
- Canceling a run is an explicit operation.

**Do not use an HTTP request or FastAPI background task as the durable job system.** Use a separate worker process backed by persisted job state.

Start with endpoints such as:

```text
GET  /healthz
GET  /readyz
POST /api/runs
GET  /api/runs/{id}
GET  /api/runs/{id}/events
POST /api/runs/{id}/answers
POST /api/runs/{id}/cancel
```

Use server-sent events for progress, with event IDs and replay after reconnect. The database remains authoritative; frontend state is a cached view.

## 7. Separate history, useful memory, and skills

Your request says both “store everything” and “only save useful things.” Resolve that by separating storage categories.


| Category | Purpose |
| :-- | :-- |
| Conversation archive | Optional retained history |
| Run records | Tasks, events, decisions, checkpoints |
| Personal memory | Selected preferences, commitments, durable facts |
| Knowledge sources | Documents and original evidence |
| Skills | Versioned procedures with tests and permissions |

A useful initial schema includes:

```text
conversations, messages
documents, chunks, embeddings
memories, memory_sources
skills, skill_versions
runs, tasks, events, approvals, artifacts
eval_cases, eval_results
```

Memory records should include source IDs, scope, timestamps, validity, and any superseded record.

The write policy should:

- Save explicit `remember` instructions.
- Propose durable preferences and commitments.
- Reject duplicates and transient chatter.
- Never turn unsupported assistant output into a user fact.
- Never store API keys as conversational memory.
- Preserve source ancestry through summaries.
- Support correction and deletion, including derived indexes and caches.

“Learning” initially means better stored preferences and approved procedures—not automatic weight training or silently rewriting system instructions.

Start retrieval with SQLite FTS5. Add local embeddings and a SQLite-compatible vector index when your evals demonstrate a benefit. Reindex when the embedding model changes.

## 8. Make privacy an enforced policy

**Self-hosted storage does not make remote model calls private.** Cloud models, external embeddings, web search queries, and integrations can all disclose data.

Define three modes:

- **Local-only:** local inference and embeddings; external network tools disabled.
- **Hybrid:** selected content may leave after policy checks or approval.
- **Cloud-enabled:** explicitly selected remote services are allowed.

Keep ordinary configuration in:

```text
config/settings.toml
```

Keep personal deployment secrets in a Git-ignored `.env`, a secret file, or an OS-backed secret store. The model configuration should reference secret names rather than contain their values.

For distributed BYOK deployments:

- Default to ephemeral browser/session credentials.
- Do not persist or log provider keys.
- Make browser persistence opt-in.
- Encrypt imported/exported key bundles.
- Explain that browser storage remains exposed to malicious scripts in that origin.

There is also a real product tradeoff: **a run cannot resume after a server restart using a key that was never durably stored.** Either request it again or offer an explicitly authorized encrypted credential vault.

For code execution, use a separately managed restricted sandbox: no host secrets, no application database mount, non-root execution, resource/time limits, and network off by default. Do not mount the Docker socket into the API container.

## 9. Keep the deployment small—and be honest about Cloud Run

For local deployment, begin with:

- `api`: FastAPI, optionally serving the built frontend.
- `worker`: the same Python package, running the job loop.
- Optional local model service.
- A persistent local `data/` volume shared by API and worker.

SQLite is a reasonable single-user starting point with short transactions, a busy timeout, controlled write concurrency, and a tested backup/restore procedure.

**Cloud Run is a different persistence profile.** Its writable container filesystem is in-memory and instance-local; it is not a durable home for your SQLite database. See the [Cloud Run container contract](https://docs.cloud.google.com/run/docs/container-contract).

If one local SQLite database is a firm requirement, deploy first on your own machine or a single persistent VM. If Cloud Run later becomes important, move durable state to a managed database and artifacts to object storage, with durable worker execution. Do not assume changing the Docker destination solves persistence.

## 10. Build in this order

| Milestone | Deliverable | Acceptance test |
| :-- | :-- | :-- |
| **1. Architecture scaffold** | ICM maps, playbook, schemas, configuration, threat model | A new agent can locate the correct subsystem without reading the whole repo |
| **2. Grounded chat** | Markdown/PDF import, search, citations, one provider | Answers cite source passages and abstain when evidence is absent |
| **3. Durable research** | Approved spec, worker, checkpoints, streamed events | Close the browser and restart the worker; the run remains recoverable |
| **4. Selective memory** | Remember, recall, correction, morning briefing | A corrected preference overrides its obsolete version |
| **5. Bounded multi-agent work** | Parallel researchers, writer, verifier | Workers receive scoped context and stay within run budgets |
| **6. Integrations** | Calendar, Notion, Obsidian, Google Docs, WhatsApp | Permissions and retry behavior are tested per integration |

Add compare mode after single-run behavior is reliable. Start by comparing models on **the same frozen evidence packet**, which isolates answer quality. Full independent research runs compare the entire system and incur separate search and model costs.

The main commands can remain simple:

```bash
kbos brainstorm "Research quantum computing"
kbos dispatch spec.md
kbos monitor <run-id>
kbos remember "Prefer concise reports with primary sources"
kbos recall --recent
kbos today
kbos eval run
```

Ship evals alongside the first working feature: citation correctness, abstention, changed preferences, prompt injection in documents, restart recovery, duplicate calendar writes, secret leakage, and budget adherence. Track quality, tokens, latency, and total cost—not quality alone.

**Your first implementation target should be one complete path: import notes → ask a question → retrieve evidence → produce a cited answer → save one useful memory → resume tomorrow.** Once that works and passes tests, add a director and background workers. That sequence gives KBOS a dependable foundation without turning “a second brain” into a framework you must spend all day supervising.

**Use your existing ICM-Memory-Agent repository as the foundation, but separate three things clearly: instructions, execution, and stored knowledge.** Below is a concrete ICM scaffold, a four-role runtime, and a SQLite schema with a selective memory-write policy.

This is an **architecture and migration plan—not a completed reorganization**. The repository’s current README already describes a SQLite store, an online loop, memory-writing gates, provider adapters, and background pipelines; it also documents several gaps that should be fixed before adding more agents. Repository README

## 1. Establish the boundaries

Make these the project’s non-negotiable rules:


| Concern | Authoritative location | Rule |
| :-- | :-- | :-- |
| Agent instructions | Versioned Markdown and YAML | Explain behavior; do not enforce permissions |
| Execution state | SQLite | Runs, tasks, leases, approvals, and events survive restarts |
| Personal memory | SQLite | Only the memory service can activate or revise memories |
| Original evidence | SQLite records plus source files | Every derived claim links back to its origins |
| Generated artifacts | Private per-run directories | Never write results into reusable workflow templates |
| Secrets | Environment or a dedicated credential store | Never put keys in memory, prompts, event payloads, or Git |
| Architecture decisions | `docs/decisions/` | Record why a boundary exists before changing it |

These are proposed KBOS rules. They adapt ICM’s distinction between stable reference material and per-run working artifacts, rather than treating folder structure as a replacement for a durable execution engine.[^1_1]

**Every authored folder gets a `CONTEXT.md`, but agents must not recursively load all of them.** The file is a local navigation and operating contract—not another document to paste into every prompt.

## 2. Map the repository

Use this as the **target structure**. Keep the current implementation working while moving modules into it incrementally.

```text
kbos/
├── README.md
├── AGENTS.md
├── CLAUDE.md
├── CONTEXT.md
├── pyproject.toml
├── compose.yaml
├── .env.example
├── .gitignore
│
├── .claude/
│   ├── CONTEXT.md
│   └── commands/
│       ├── CONTEXT.md
│       └── icm-architect.md
│
├── playbooks/
│   ├── CONTEXT.md
│   ├── icm-architect.md
│   ├── implement-feature.md
│   └── recover-run.md
│
├── docs/
│   ├── CONTEXT.md
│   ├── architecture.md
│   ├── runtime.md
│   ├── memory.md
│   ├── security.md
│   ├── migration-map.md
│   └── decisions/
│       ├── CONTEXT.md
│       └── 0001-small-durable-runtime.md
│
├── config/
│   ├── CONTEXT.md
│   ├── settings.example.toml
│   ├── agents.yaml
│   └── policies/
│       ├── CONTEXT.md
│       ├── memory.yaml
│       ├── permissions.yaml
│       └── retention.yaml
│
├── agents/
│   ├── CONTEXT.md
│   ├── director/
│   │   ├── CONTEXT.md
│   │   └── instructions.md
│   ├── researcher/
│   │   ├── CONTEXT.md
│   │   └── instructions.md
│   ├── writer/
│   │   ├── CONTEXT.md
│   │   └── instructions.md
│   └── verifier/
│       ├── CONTEXT.md
│       └── instructions.md
│
├── contracts/
│   ├── CONTEXT.md
│   ├── research-spec.schema.json
│   ├── evidence-packet.schema.json
│   ├── verification.schema.json
│   └── memory-proposal.schema.json
│
├── workflows/
│   ├── CONTEXT.md
│   └── deep-research/
│       ├── CONTEXT.md
│       ├── workflow.yaml
│       ├── references/
│       │   ├── CONTEXT.md
│       │   └── evidence-rules.md
│       └── stages/
│           ├── CONTEXT.md
│           ├── 01-scope/
│           │   └── CONTEXT.md
│           ├── 02-retrieve/
│           │   └── CONTEXT.md
│           ├── 03-write/
│           │   └── CONTEXT.md
│           └── 04-verify/
│               └── CONTEXT.md
│
├── src/
│   ├── CONTEXT.md
│   └── kbos/
│       ├── CONTEXT.md
│       ├── api/
│       │   ├── CONTEXT.md
│       │   ├── app.py
│       │   ├── auth.py
│       │   └── routes.py
│       ├── runtime/
│       │   ├── CONTEXT.md
│       │   ├── director.py
│       │   ├── scheduler.py
│       │   ├── worker.py
│       │   ├── context.py
│       │   └── events.py
│       ├── memory/
│       │   ├── CONTEXT.md
│       │   ├── service.py
│       │   ├── policy.py
│       │   └── retrieval.py
│       ├── knowledge/
│       │   ├── CONTEXT.md
│       │   ├── ingest.py
│       │   ├── chunking.py
│       │   └── search.py
│       ├── providers/
│       │   ├── CONTEXT.md
│       │   ├── base.py
│       │   ├── openai.py
│       │   ├── anthropic.py
│       │   └── compatible.py
│       ├── tools/
│       │   ├── CONTEXT.md
│       │   ├── registry.py
│       │   └── permissions.py
│       ├── storage/
│       │   ├── CONTEXT.md
│       │   ├── database.py
│       │   ├── repositories.py
│       │   └── migrations/
│       │       ├── CONTEXT.md
│       │       └── 0001_initial.sql
│       └── cli/
│           ├── CONTEXT.md
│           └── main.py
│
├── web/
│   ├── CONTEXT.md
│   └── src/
│       ├── CONTEXT.md
│       ├── api.ts
│       ├── research-state.ts
│       └── screens/
│           └── CONTEXT.md
│
├── tests/
│   ├── CONTEXT.md
│   ├── unit/
│   │   └── CONTEXT.md
│   └── integration/
│       └── CONTEXT.md
│
├── evals/
│   ├── CONTEXT.md
│   ├── cases/
│   │   └── CONTEXT.md
│   └── run.py
│
├── deploy/
│   ├── CONTEXT.md
│   └── Dockerfile
│
└── data/                         # Private; ignored by Git
    ├── CONTEXT.md
    ├── kbos.sqlite
    ├── sources/
    └── runs/
        └── <run-id>/
            ├── CONTEXT.md
            ├── manifest.json
            └── stages/
```

For generated run folders, create short `CONTEXT.md` files automatically. Exclude dependency folders, caches, Git internals, and build output from the “every folder” rule.

### Existing-to-target mapping

These source paths are identified in the current README; the destinations below are proposed, not changes already made. Existing implementation


| Existing location | Proposed destination | Treatment |
| :-- | :-- | :-- |
| `runtime/storage.py` | `src/kbos/storage/` | Preserve behavior first; migrate data separately |
| `runtime/memory_writer.py` | `src/kbos/memory/service.py` | Keep one authoritative memory-write gate |
| `runtime/runner.py` | `src/kbos/runtime/worker.py` | Extract its existing loop before adding scheduling |
| `runtime/models.py` | `src/kbos/providers/` | Preserve adapter tests; normalize responses |
| `runtime/embeddings.py` | `src/kbos/knowledge/` | Add embedding model/version metadata |
| `runtime/contracts.py` | Shared contract-validation module | Keep schemas authoritative |
| `runtime/background.py` | Scheduled maintenance handlers | Do not turn each maintenance step into a permanent agent |
| `runtime/learning.py` | Experimental, disabled subsystem | Keep parameter training outside the MVP |
| `orchestrator/` | `workflows/` and `config/` | Separate workflow definitions from deployment policy |
| `policies/` | `config/policies/` and `docs/security.md` | Separate executable settings from explanations |
| Existing agent folders | Four roles plus ordinary functions | Preserve useful instructions without preserving unnecessary agent count |

**Do not create two competing implementations.** During migration, old imports may temporarily forward to the new modules, but only one implementation should own each behavior.

## 3. Standardize `CONTEXT.md`

Use one short format everywhere:

```markdown
# Context: src/kbos/memory

## Purpose
Own selective long-term memory: admission, recall, correction, and forgetting.

## Start here
- service.py: public memory API and transaction boundaries.
- policy.py: deterministic admission rules.
- retrieval.py: scoped, bounded recall.

## File map
- service.py: coordinates validation, provenance, and writes.
- policy.py: returns accept, propose, reject, duplicate, or conflict.
- retrieval.py: excludes inactive and expired memories.

## Inputs and outputs
Input: validated memory proposals with source identifiers.
Output: memory decisions and source-backed memory records.

## Dependencies
May use storage repositories and contract validation.
Must not import HTTP routes or frontend code.

## Invariants
- Model output alone cannot establish a personal fact.
- Retrieval never silently changes memory content.
- Corrections preserve lineage.
- Secrets never enter personal memory.

## Verification
Run memory unit tests and correction/deletion integration tests.

## Read next only if needed
- docs/memory.md for lifecycle rules.
- config/policies/memory.yaml for deployment policy.
```

Set a project convention of roughly **150–300 words per folder map**. That is a proposed documentation budget, not a claimed optimal token count.

For a one-file folder, a five-line context file is enough. The objective is predictable navigation, not maximum documentation.

### Define `/icm-architect`

The command should route to the playbook and follow this contract:

```markdown
# ICM Architect

1. Read AGENTS.md and the repository CONTEXT.md.
2. Identify the requested subsystem.
3. Read only that subsystem's context and relevant dependencies.
4. Inventory existing files, imports, tests, and persisted data formats.
5. Produce a proposed old-path → new-path migration map.
6. Identify compatibility and data-migration risks.
7. Stop for approval before moving or deleting existing files.
8. Apply approved changes in small, independently testable batches.
9. Update affected CONTEXT.md files in the same change.
10. Report tests actually run, remaining risks, and the next action.

Never:
- Recursively load the entire repository.
- Move private data into tracked directories.
- Rewrite behavior while performing a mechanical relocation.
- Claim validation that was not executed.
```

This follows ICM’s emphasis on scoped inputs, explicit stage contracts, and inspectable intermediate outputs.[^1_1]

## 4. Use four agent roles

**One director and three worker types are enough.** They are roles executed by a bounded worker pool—not four permanently running conversations.


| Role | Responsibility | Allowed inputs | Required output |
| :-- | :-- | :-- | :-- |
| Director | Turn a goal into an approved spec and task graph | Goal, relevant preferences, workflow contract | `spec.json`, task dependencies, clarification questions |
| Researcher | Gather evidence and identify gaps | Approved spec, retrieval policy, scoped tools | `evidence.json`, source records, unresolved questions |
| Writer | Produce a deliverable from admitted evidence | Spec, evidence packet, style preferences | `report.md` with resolvable citations |
| Verifier | Check requirements and evidence support | Spec, report, cited evidence | `verification.json`, defects, pass/fail |

The director does **not** grant permissions, execute arbitrary shell commands, or bypass approvals. Python owns those decisions.

The memory writer, scheduler, importer, citation resolver, and event publisher are **ordinary services**, not additional agents.

### Workflow sequence

```text
Goal
  ↓
Director drafts spec
  ↓
User approves or edits spec
  ↓
Researcher task(s)
  ↓
Writer
  ↓
Verifier
  ├── Pass → completed
  ├── Missing evidence → bounded researcher repair
  ├── Writing defect → bounded writer repair
  └── User decision needed → blocked
```

Start with a maximum of **two simultaneous worker tasks** and **one repair cycle**. Make both configurable; these are conservative starting limits, not performance findings.

### Visible turn loop

```text
1. Load checkpoint
2. Assemble permitted context
3. Ask the model for the next structured action
4. Validate the action and budget
5. Request approval when required
6. Execute the tool
7. Persist the observation and progress event
8. Commit the checkpoint
9. Continue, block, fail, cancel, or finish
```

Show stages, tool actions, evidence, blockers, and results in the dashboard. Do not label these events as the model’s private internal reasoning.

Each model call should receive a context manifest:

```json
{
  "run_id": "run_...",
  "task_id": "task_...",
  "role": "researcher",
  "workflow_version": "deep-research-v1",
  "instruction_files": [
    "agents/researcher/instructions.md",
    "workflows/deep-research/stages/02-retrieve/CONTEXT.md"
  ],
  "input_artifact_ids": ["artifact_spec_..."],
  "memory_ids": ["memory_..."],
  "allowed_tools": ["knowledge.search", "web.search"],
  "context_budget_tokens": 8000
}
```

Persist the manifest and instruction hashes. Load the exact referenced artifacts—not an accumulated conversation from every previous worker.

## 5. Define the SQLite core

Use **one database for structured state**, with PDFs and large artifacts stored under `data/` and referenced by path and hash.

For the first release, define the security boundary as **one authenticated owner per deployment**. Project identifiers filter retrieval; they are not a substitute for authorization.

### Table responsibilities

| Tables | Responsibility |
| :-- | :-- |
| `projects` | Project-level organization |
| `sources`, `source_edges` | Original observations and derivation lineage |
| `runs`, `tasks`, `task_dependencies` | Durable workflow execution |
| `events` | Reconnectable dashboard progress |
| `approvals` | Explicit authorization records |
| `memories`, `memory_sources` | Useful retained knowledge and supporting evidence |
| `memory_decisions` | Why a memory was accepted, rejected, or flagged |
| `skills` | Versioned, reviewable procedures |

The following is a proposed **initial schema**, suitable for saving as `0001_initial.sql`. It is not a migration script for the existing database; that requires inspecting its actual schema and writing a separate importer.

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA busy_timeout = 5000;

CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

-- Sources include archived messages, document chunks, web evidence,
-- tool observations, explicit confirmations, and generated artifacts.
CREATE TABLE sources (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL CHECK (kind IN (
        'user_message', 'assistant_message', 'document', 'chunk',
        'web', 'tool_observation', 'user_confirmation', 'artifact'
    )),
    session_id TEXT,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    locator TEXT,
    content_hash TEXT NOT NULL,
    observed_at INTEGER NOT NULL,
    expires_at INTEGER,
    metadata_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(metadata_json))
);

CREATE INDEX sources_project_time
    ON sources(project_id, observed_at DESC);

-- A generated summary can have several original inputs.
CREATE TABLE source_edges (
    derived_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    origin_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    relation TEXT NOT NULL CHECK (
        relation IN ('derived_from', 'extracted_from')
    ),
    PRIMARY KEY (derived_id, origin_id, relation),
    CHECK (derived_id <> origin_id)
);

CREATE TABLE runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    goal TEXT NOT NULL,
    spec_source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
    workflow_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'draft', 'queued', 'running', 'blocked',
        'awaiting_approval', 'completed', 'failed', 'canceled'
    )),
    config_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(config_json)),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (
        role IN ('director', 'researcher', 'writer', 'verifier')
    ),
    stage TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'queued', 'running', 'blocked', 'awaiting_approval',
        'completed', 'failed', 'canceled'
    )),
    input_json TEXT NOT NULL CHECK (json_valid(input_json)),
    checkpoint_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(checkpoint_json)),
    result_source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
    attempt INTEGER NOT NULL DEFAULT 0 CHECK (attempt >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 2 CHECK (max_attempts > 0),
    lease_token TEXT,
    lease_expires_at INTEGER,
    error_code TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    UNIQUE (id, run_id)
);

CREATE INDEX tasks_ready
    ON tasks(status, lease_expires_at, created_at);

CREATE TABLE task_dependencies (
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL,
    depends_on_id TEXT NOT NULL,
    PRIMARY KEY (task_id, depends_on_id),
    FOREIGN KEY (task_id, run_id)
        REFERENCES tasks(id, run_id) ON DELETE CASCADE,
    FOREIGN KEY (depends_on_id, run_id)
        REFERENCES tasks(id, run_id) ON DELETE CASCADE,
    CHECK (task_id <> depends_on_id)
);

CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    task_id TEXT,
    type TEXT NOT NULL,
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    created_at INTEGER NOT NULL,
    FOREIGN KEY (task_id, run_id)
        REFERENCES tasks(id, run_id) ON DELETE CASCADE
);

CREATE INDEX events_replay ON events(run_id, id);

CREATE TABLE approvals (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    action_json TEXT NOT NULL CHECK (json_valid(action_json)),
    action_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'approved', 'rejected', 'expired')
    ),
    requested_at INTEGER NOT NULL,
    decided_at INTEGER,
    decided_by TEXT,
    expires_at INTEGER NOT NULL
);

CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL CHECK (kind IN (
        'preference', 'fact', 'decision', 'commitment', 'lesson'
    )),
    subject TEXT NOT NULL,
    content TEXT NOT NULL,
    slot_key TEXT,
    dedup_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'proposed', 'active', 'superseded', 'disputed', 'archived'
    )),
    authority TEXT NOT NULL CHECK (authority IN (
        'explicit_user', 'confirmed_user', 'observed', 'inferred'
    )),
    sensitivity TEXT NOT NULL DEFAULT 'personal'
        CHECK (sensitivity IN ('ordinary', 'personal', 'sensitive')),
    supersedes_id TEXT REFERENCES memories(id) ON DELETE SET NULL,
    policy_version TEXT NOT NULL,
    valid_from INTEGER NOT NULL,
    valid_until INTEGER,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK (supersedes_id IS NULL OR supersedes_id <> id)
);

-- Example slot: "report.preferred_length".
-- Multi-valued memories leave slot_key NULL.
CREATE UNIQUE INDEX one_active_memory_per_slot
    ON memories(project_id, slot_key)
    WHERE status = 'active' AND slot_key IS NOT NULL;

CREATE UNIQUE INDEX no_active_exact_duplicates
    ON memories(project_id, kind, dedup_hash)
    WHERE status = 'active';

CREATE TABLE memory_sources (
    memory_id TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    relation TEXT NOT NULL CHECK (
        relation IN ('supports', 'contradicts', 'corrects')
    ),
    PRIMARY KEY (memory_id, source_id, relation)
);

CREATE TABLE memory_decisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
    memory_id TEXT REFERENCES memories(id) ON DELETE SET NULL,
    action TEXT NOT NULL CHECK (action IN (
        'accept', 'propose', 'reject', 'duplicate',
        'conflict', 'supersede', 'forget'
    )),
    reason_code TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE skills (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    name TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    instructions TEXT NOT NULL,
    permissions_json TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(permissions_json)),
    status TEXT NOT NULL CHECK (
        status IN ('draft', 'validated', 'approved', 'retired')
    ),
    evidence_source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
    eval_artifact_source_id TEXT REFERENCES sources(id)
        ON DELETE SET NULL,
    approved_by TEXT,
    approved_at INTEGER,
    UNIQUE (project_id, name, version)
);
```


### Enforce missing invariants

SQL is only part of the implementation. The application service must additionally enforce:

- Dependency graphs and source lineage contain no cycles.
- Linked sources, tasks, and memories belong to the permitted project.
- Active memories have live supporting evidence.
- Only approved skills enter execution context.
- Approval applies to the exact action hash, parameters, and expiration.
- Task completion requires the current lease token.
- A task cannot run before its dependencies complete.
- Event payloads and errors are redacted before persistence.

Claim tasks using a short `BEGIN IMMEDIATE` transaction; perform model and network calls **outside** that transaction.

SQLite WAL permits concurrent readers but still has one writer, requires same-host coordination, and can return busy errors. Keep transactions short, configure connections consistently, and use a local persistent volume—not a network-shared database file. [SQLite WAL documentation](https://www.sqlite.org/wal.html)

Also verify that the deployed SQLite build includes the documented **WAL-reset bug fix**; do not infer that from the Python version alone. [SQLite fix details](https://www.sqlite.org/wal.html)

## 6. Define memory admission

**Archive and memory are different products.**

An archive may retain permitted conversation history. Personal memory contains only selected information that should influence future behavior.

The memory research you supplied treats encoding, updating, retrieval, condensation, and forgetting as distinct operations; KBOS should expose and test those operations separately.[^1_2]

### Admission pipeline

```text
Incoming observation
  ↓
Redact secrets and apply retention consent
  ↓
Extract structured memory candidates
  ↓
Require source IDs and provenance
  ↓
Check durability, scope, duplicates, and conflicts
  ↓
Accept / propose / reject / duplicate / conflict
  ↓
Commit memory and decision atomically
```

The LLM may **propose** a memory. Deterministic policy and database transactions decide whether it becomes active.

### Initial decision rules

| Situation | Decision |
| :-- | :-- |
| “Remember that I prefer concise reports.” | Accept, unless prohibited content is present |
| Clear, non-sensitive durable preference from an authenticated user | Auto-accept only when that policy is enabled |
| Inferred preference | Propose; do not silently promote |
| Temporary request or incidental chatter | Reject from long-term memory |
| Unsupported assistant statement | Reject as a personal fact |
| API key, password, token, or recovery code | Reject and redact |
| Exact duplicate | Link genuinely new evidence if useful; do not create another memory |
| Explicit correction to an existing preference | Supersede transactionally |
| Ambiguous contradiction | Flag as conflict and ask for clarification |
| Successful task outcome | Consider a source-backed lesson |
| Suggested reusable procedure | Save as a draft skill; require evaluation and approval |

**Repetition is not independent corroboration.** Several summaries originating from one message still have one underlying source.

Keep memory strength separate from retrieval frequency: recalling a record may update usage metadata, but must not make its contents more authoritative.

The supplied reconsolidation paper distinguishes reorganizing retrieval relationships from rewriting original memory content; that supports keeping optional retrieval optimization separate from factual revision.[^1_3]

### Corrections and forgetting

For an explicit correction:

```text
BEGIN TRANSACTION
  Validate replacement and source
  Mark previous record superseded
  Insert replacement as active
  Link replacement to correction source
  Record supersession decision
COMMIT
```

For forgetting:

1. Find the original sources and all derived records.
2. Delete or invalidate dependent memories and search entries.
3. Remove retained artifact copies and cached exports within the requested scope.
4. Record a content-free deletion event.
5. Apply the backup-retention policy.

A foreign-key cascade that deletes only `memory_sources` is **not sufficient**: it could leave an unsupported active memory. Implement dependency invalidation explicitly.

Likewise, deleting live rows is not a promise of immediate forensic erasure; SQLite free pages, auxiliary storage, exported artifacts, and backups require a separate retention and erasure policy. [SQLite deletion behavior](https://www3.sqlite.org/faq.html)

### Recall policy

Use separate retrieval profiles:

- **Chat:** relevant active memories plus source-backed knowledge.
- **Researcher:** project constraints and a bounded evidence packet.
- **Writer:** admitted evidence and applicable style preferences.
- **Verifier:** requirements, report, and cited evidence.
- **Morning briefing:** unfinished commitments, blocked runs, recent decisions, and suggested next actions.

Never retrieve superseded, archived, expired, or unresolved disputed memories as current facts.

## 7. Make the migration measurable

The repository README documents limitations including untagged embeddings, weak injection filtering, release artifacts retaining deleted text, and configuration files not actually controlling the runtime. Treat these as migration acceptance criteria, not reasons to add another orchestration layer. Documented limitations

Implement in these batches:


| Batch | Change | Acceptance condition |
| :-- | :-- | :-- |
| 1 | Add ICM maps and architect playbook | Every authored folder has an accurate map; existing behavior unchanged |
| 2 | Establish package boundaries | Existing tests still pass; no duplicated implementation |
| 3 | Add schema migration and importer | Existing data survives; provenance and deletion tests pass |
| 4 | Add scheduler and persisted events | Restarting a worker does not lose the run |
| 5 | Execute four-role workflow | Each role receives only its declared context |
| 6 | Add dashboard and commands | Blockers, approvals, evidence, and completion are visible |

The first regression suite should cover **correction precedence, cross-project isolation, deletion through lineage, duplicate task claims, stale leases, reconnectable event streaming, unsupported-answer abstention, and secret redaction**.

Keep the public commands small:

```bash
kbos brainstorm "Research quantum computing"
kbos dispatch spec.json
kbos monitor <run-id>
kbos remember "Prefer concise reports"
kbos recall --recent
kbos today
kbos eval run
```

For installation and configuration, reserve **`config/settings.toml` for non-secret settings** and **`.env` for personal deployment keys**. The first usable release should complete one durable path: **approved spec → evidence → cited report → verification → selective memory → recall after restart**.

<span style="display:none">[^1_10][^1_11][^1_12][^1_13][^1_14][^1_15][^1_16][^1_17][^1_18][^1_19][^1_20][^1_21][^1_22][^1_23][^1_24][^1_25][^1_26][^1_27][^1_28][^1_29][^1_30][^1_31][^1_32][^1_33][^1_34][^1_35][^1_36][^1_37][^1_38][^1_39][^1_4][^1_40][^1_41][^1_42][^1_43][^1_44][^1_45][^1_46][^1_47][^1_48][^1_49][^1_5][^1_50][^1_51][^1_52][^1_53][^1_54][^1_55][^1_56][^1_57][^1_58][^1_59][^1_6][^1_60][^1_61][^1_62][^1_63][^1_64][^1_65][^1_66][^1_7][^1_8][^1_9]</span>

<div align="center">⁂</div>

[^1_1]: Interpretable-Context-Methodology-Folder-Structure-as-Agent.pdf

[^1_2]: Rethinking-Memory-in-LLM-based-Agents-Representations-Operations-and-Emerging-Topics-1.pdf

[^1_3]: Retrieval-Driven-Memory-Reconsolidation-for-Long-Term-LLM-Agents.pdf

[^1_4]: AI-Meets-Brain-Memory-Systems-from-Cognitive-Neuroscience-to-Autonomous-Agents-1.pdf

[^1_5]: The-AI-Hippocampus-How-Far-are-We-From-Human-Memory.pdf

[^1_6]: Latent-learning-episodic-memory-complements-parametric-learning-by-enabling-flexible-reuse-of-experiences.pdf

[^1_7]: From-RAG-to-Memory-Non-Parametric-Continual-Learning-for-Large-Language-Models.pdf

[^1_8]: Rethinking-Memory-in-LLM-based-Agents-Representations-Operations-and-Emerging-Topics.pdf

[^1_9]: From-Human-Memory-to-AI-Memory-A-Survey-on-Memory-Mechanisms-in-the-Era-of-LLMs.pdf

[^1_10]: AutoMem-Automated-Learning-of-Memory-as-a-Cognitive-Skill.pdf

[^1_11]: Memory-Augmented-Transformers-A-Systematic-Review-from-Neuroscience-Principles-to-Enhanced-Model-Architectures.pdf

[^1_12]: AI-Meets-Brain-Memory-Systems-from-Cognitive-Neuroscience-to-Autonomous-Agents.pdf

[^1_13]: https://code.claude.com/docs/en/slash-commands

[^1_14]: https://claude.com/resources/articles/steering-claude-code-skills-hooks-rules-subagents-and-more

[^1_15]: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.md

[^1_16]: https://docs-1229323288-fastapi.etchblok.com/v8/guides/responses-streaming

[^1_17]: https://support.claude.com/en/articles/12512198-how-to-create-custom-skills%23:~:text=Create%20a%20skill.md%20file,-Every%20skill%20consists%20of%20a

[^1_18]: https://claude.com/docs/skills/how-to

[^1_19]: https://sqlite.org/foreignkeys.html

[^1_20]: https://code.claude.com/docs/zh-TW/agent-sdk/slash-commands

[^1_21]: https://fastapi.tiangolo.com/reference/background/

[^1_22]: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview

[^1_23]: https://code.claude.com/docs/ja/agent-sdk/slash-commands

[^1_24]: https://claude.com/docs/skills/overview

[^1_25]: https://platform.claude.com/docs/en/managed-agents/skills

[^1_26]: https://code.claude.com/docs/en/best-practices

[^1_27]: https://code.claude.com/docs/en/commands

[^1_28]: https://github.com/stickwithfiddle-sys/interpretable-context-methodology-template

[^1_29]: https://github.com/RinDig/Interpretable-Context-Methodology/blob/main/README.md

[^1_30]: https://x.com/i/article/2087886985705009421

[^1_31]: https://x.com/tomcrawshaw01/article/2087886985705009421

[^1_32]: https://tutorialq.com/dev/sql/sqlite-essentials

[^1_33]: https://github.com/RinDig/icm-architect/blob/main/README.md

[^1_34]: https://github.com/brianmercier23/icm-workspaces

[^1_35]: https://www.fastapiinteractive.com/fastapi-basics/35-background-tasks

[^1_36]: https://www.fastapiinteractive.com/fastapi-basics/35-background-tasks/theory

[^1_37]: https://devdocs.io/sqlite/

[^1_38]: https://github.com/RinDig/icm-architect/blob/main/SKILL.md

[^1_39]: https://docs.telusko.com/docs/fastapi/files-forms-and-background-tasks/backgroundtasks-in-fastapi

[^1_40]: https://github.com/apachecn-archive/fastapi/blob/master/docs/en/docs/tutorial/background-tasks.md

[^1_41]: https://github.com/executiveusa/vibe-engineering/blob/main/docs/governance/SOURCE-PROVENANCE-LEDGER.md

[^1_42]: https://github.com/timerloggedout-spec/termux-monorepo

[^1_43]: https://sqlite.org/forum/info/3cda55f520ac847d

[^1_44]: https://sqlite.org/forum/forumpost/8ecb8f7b27

[^1_45]: http://www2.sqlite.org/matrix/matrix_dforeignkeys.html

[^1_46]: https://www2.sqlite.org/draft/matrix/foreignkeys.html

[^1_47]: https://aiagentboard.org/p/01M1YKC990KWQGZKTT43FCSZ5H

[^1_48]: https://sqlite.org/forum/forumpost/a966456876

[^1_49]: https://github.com/go-again/sqlite/blob/v0.12.0/fts/options.go

[^1_50]: https://github.com/go-again/sqlite/blob/v0.12.0/fts/triggers.go

[^1_51]: https://gosqlite.com/docs/reference/api/fts/

[^1_52]: https://www2.sqlite.org/draft/matrix/requirements.html

[^1_53]: https://www2.sqlite.org/matrix/wal.html

[^1_54]: https://www2.sqlite.org/draft/matrix/wal.html

[^1_55]: https://www2.sqlite.org/wal.html

[^1_56]: http://www2.sqlite.org/draft/wal.html

[^1_57]: https://sqlite.org/fts5.html

[^1_58]: https://sqlite.org/bugs/info/552f36384c7900ef72448f71118f9c6fe8aa2553e7ef617ef7323c3d0f54b104

[^1_59]: https://github.com/pvliesdonk/markdown-vault-mcp/blob/main/docs/design/reference/sqlite-fts5.md

[^1_60]: https://github.com/fastapi/fastapi/blob/master/docs/de/docs/tutorial/background-tasks.md

[^1_61]: https://github.com/fastapi/full-stack-fastapi-template/discussions/1237

[^1_62]: https://www2.sqlite.org/matrix/c3ref/busy_timeout.html

[^1_63]: https://www3.sqlite.org/faq.html

[^1_64]: https://fastapi.tiangolo.com/tutorial/background-tasks/

[^1_65]: https://docs.cloud.google.com/run/docs/container-contract

[^1_66]: https://www.sqlite.org/wal.html

