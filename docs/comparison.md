# How KBOS compares: second brains that learn

Seven tools, ten dimensions, from each tool's **public documentation** as of 2026-11-01. This is not a hands-on test:
"described" and "not verified" mean exactly that. The KBOS row is filled from the code, and each cell names the
command or file that shows it, so you can check it. Corrections with a source are welcome.

The "does it actually learn?" tests behind the KBOS row are in [benchmark.md](benchmark.md#does-it-learn).

## The ten dimensions
1. Storage format · 2. Local/offline boundary · 3. Retrieval · 4. Write-back · 5. Consolidation ·
6. Contradiction handling · 7. Adaptation · 8. Automation · 9. Workflow scope · 10. Inspectability / portability

## KBOS, with the evidence
| # | KBOS | Check it |
|---|---|---|
| 1 | One SQLite file (FTS5 search, optional SQLCipher encryption); your notes and files stay where they are | `app/src/kbos/storage/`, `kbos secure encrypt-db` |
| 2 | Privacy level `local`: only local models (Ollama), and Telegram, WhatsApp, Google and ICS are blocked unless you list them | `kbos privacy`, `factory/config/settings.example.toml` `[privacy]` |
| 3 | Keyword plus optional embeddings, scoped to a project or client, with a relevance floor (it says "nothing reliable" instead of guessing) and approved claims | `kbos recall`, MCP `recall` / `search_knowledge` |
| 4 | Every write goes through an admission gate: trust by source, and a trust ladder (gated / review / auto). What another AI tool proposes waits for you | `kbos memory review`, `memory/metamemory/admission.py` |
| 5 | Sleep links memories, finds themes and builds **claims** from 2+ independent sources. Exceptions are kept beside the claim, not merged into it. It proposes; you approve | `kbos sleep`, `kbos claims` |
| 6 | "From now on" replaces the old value (kept as history), unresolved disagreements are shown as DISPUTED, and a scoped or one-off exception never overrides the rule | `kbos trustbench` (stale + exception), `kbos recall --as-of` |
| 7 | Memory arrives on its own: a session-start brief for the folder you're in. Also: rules from repeated mistakes, standing answers per project | `kbos context`, `kbos connect claude-code --hook`, `kbos standing` |
| 8 | A sleep loop, connector sync, proactive nudges, research workers and a shared board | `kbos up`, `kbos sync`, `kbos nudges` |
| 9 | One person. Project and client scopes keep work apart; not a multi-user team workspace | `memory/semantic/store.py` scopes |
| 10 | Every answer shows what it used and what it left out. Also: source links, history, versioned claim releases, export/import, erasure receipts | `kbos memory why <id>`, `kbos memory export --format md`, `kbos privacy` |

### Where KBOS is weaker
- **Not plain files.** Memory lives in SQLite, not in a Markdown vault. `kbos memory export --format md` gives you
  everything as files, but they're an export, not the source of truth.
- **Single user.** No shared team workspace or access control between people.
- **It doesn't rewrite itself.** Consolidation proposes claims and rules for you to approve rather than promoting
  nightly summaries on its own. That's slower to "learn", and it's on purpose.
- **Co-activation isn't learning here.** KBOS strengthens a link between memories only after a verified good
  outcome (`memory/loop/reconsolidate.py`), not just because two memories were retrieved together.

## The other seven (documentation-based)
| Tool | 1 Storage | 2 Local boundary | 3 Retrieval | 4 Write-back | 5 Consolidation |
|---|---|---|---|---|---|
| Cortex (Ari architecture) | Canonical local files; derived SQLite + vectors | Local defaults described; Claude use sends selected context to provider | Semantic candidates + graph + importance/recency reranking | Captured files and derived index; integration-dependent | Nightly raw → digests → durable facts (described) |
| Obsidian + AI plugins | Local Markdown vault; plugin indexes vary | Notes offline; AI boundary depends on plugin/provider | Native text/link search; semantic RAG via plugins | Manual or plugin/agent-dependent | Not native; add a memory backend |
| Notion + AI / Agent | Hosted pages and databases; export is not canonical storage | Cloud AI; not a local-model memory stack | Workspace/connector search + grounded answers + agent actions | Agent edits pages/databases; private Memories | About-page summary and memory records; general consolidation algorithm opaque |
| Taskade | Hosted projects/databases and agent knowledge | Cloud platform | Knowledge-grounded chat + tool-using agents | Agents/automations write structured project data | General automatic belief consolidation not verified |
| Hindsight + vault/client | Memory bank in database; external vault optional | Cloud or self-hosted; model execution boundary configurable | Semantic/entity/temporal/graph recall + reflect | Retain observations from configured integrations | Automatic observations; explicitly configured mental models can refresh |
| Mem0 + custom client | Managed memory backend; not a canonical Markdown vault | Managed backend evaluated here; deployment varies | Semantic memory retrieval; agent reasoning in client | Server-side extraction and memory update | Extraction/dedup documented; higher-order synthesis not established here |
| Letta + MemFS | Agent memory blocks synced to local files and git | Local memory files; agent/model deployment boundary varies | In-context memory blocks; agent-managed access | Agent edits persistent memory | Dreaming/memory subagents documented; policy configuration matters |

| Tool | 6 Contradictions | 7 Adaptation | 8 Automation | 9 Scope | 10 Inspectability |
|---|---|---|---|---|---|
| Cortex (Ari architecture) | No explicit semantic reconciliation algorithm verified | Session-start injection; co-activation reranking (described) | Hooks, file-change indexing, nightly jobs; ARI-OS workers separate | Individual/project; shared ACLs not verified | Canonical files portable; schema and implementation not audited |
| Obsidian + AI plugins | Not native; integration-dependent | Plugin/hooks-dependent | Plugins and external scripts/agents | Individual-first; sharing requires extra setup | Highly portable notes; plugin state varies |
| Notion + AI / Agent | Preference/correction memories documented; resolution policy opaque | Agent reads instructions and saved Memories | Agent actions; custom agents; Lore hooks optional | Individual + permissioned team workspaces | Human-editable memory pages; exports/API; service dependent |
| Taskade | Explicit semantic conflict policy not verified | Agents inherit updated project knowledge; learning efficacy untested | Triggers, conditions, actions, integrations | Individual + real-time team/project workflows | Project data visible; hosted agent internals less inspectable |
| Hindsight + vault/client | Vendor describes reconciliation; must test temporal/scope cases | Claude integration auto-recall/write-back; refresh may lag | APIs, hooks, consolidation and optional refresh triggers | Personal or scoped shared banks; verify access design | Source lineage and memory APIs; separate vault remains portable |
| Mem0 + custom client | Server-side conflict resolution documented | Application must call retrieval and write-back | SDK/integration-driven; client orchestrates | Scoped user/agent/run contexts | Backend records/API; application logging needed |
| Letta + MemFS | Git sync conflict tools; not proof of semantic belief reconciliation | Persistent blocks influence subsequent turns; behavior requires testing | Memory subagents, SDK/CLI; custom orchestration | Individual agents and shared-memory patterns | Git history, diffs, backups; experimental filesystem feature |

## Context portability: moving a project between AIs (M68)
Moving context from one AI to another has prior work. KBOS's capsules ([concepts](concepts/context-capsules.md)) build on it:

| | What it is | Storage and access | Who said what | Versions | Gaps a handoff still has |
|---|---|---|---|---|---|
| **CTP 0.1** (Context Transfer Protocol) | an open JSON "capsule": role, instructions, files, people | none: a payload format you paste or link | no field for it | no | no store, no revoking, no labels; KBOS exports to it (`kbos capsule show --ctp`) |
| **PromptQL** | a shared, self-improving context layer over MCP for teams | hosted knowledge graph | not documented | revision history | corrections apply team-wide, a hosted service |
| **Mnemoverse** | one memory across ChatGPT, Claude, Gemini (MCP, Actions, REST) | hosted API, one account | not documented | no | memories, not snapshots of a piece of work |
| **KBOS capsules** | saved context with an ID (`ctx_…`), loaded by MCP, the dashboard, paste or CTP | your SQLite, a share link that ends (M65 grant) | `you_said` vs `ai_suggested` (unverified), decision, constraint, open question | a parent chain per snapshot | single user; a bare ID does nothing in an app that can't reach KBOS; the receipt-per-answer is Claude Code only |

## Sources
- Cortex: https://www.aris-space.com/documents/memory/cortex
- Obsidian: https://www.taskade.com/blog/notion-vs-obsidian
- Notion: https://www.notion.com/help/notion-agent · https://www.notion.com/es-es/help/view-your-notion-agent-memories ·
  https://www.notion.com/blog/building-shared-memory-for-ai-agents-in-notion
- Taskade: https://help.taskade.com/en/articles/9495190-agent-knowledge-memory ·
  https://help.taskade.com/en/articles/12578949-how-genesis-works-workspace-dna
- Hindsight: https://vectorize.io/articles/ai-second-brain-that-learns · https://hindsight.vectorize.io/developer/mental-models
- Mem0: https://docs.mem0.ai/changelog/highlights
- Letta: https://docs.letta.com/concepts/memfs · https://docs.letta.com/reference/changelog/
- CTP: https://github.com/context-transfer-protocol/ctp-spec · PromptQL: https://promptql.io/blog/share-context-across-llms ·
  Mnemoverse: https://mnemoverse.com/docs/api/use-cases/chat-extensions
