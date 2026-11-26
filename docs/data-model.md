# Data model — one SQLite file (`data/kbos.sqlite`)

Schema source of truth: `app/src/kbos/storage/migrations/*.sql`. This page says who owns what.

| Table | Category | Written only by | Notes |
|---|---|---|---|
| `conversations`, `messages` | conversation archive | `knowledge/answer.py` | personal mode only; `citations` JSON on assistant messages |
| `documents`, `chunks`, `chunks_fts` | knowledge | `knowledge/__init__.py` | `chunks_fts.rowid = chunks.id`; content hash makes re-ingest idempotent; `documents.collection` = `main` | `reference` | `wiki` (migration 0002); `documents.project` = project folder label (0004; wiki pages have `source='wiki'`, `source_id`=page slug) |
| `embeddings` | knowledge | (reserved) | optional vectors; add when evals show keyword search misses |
| `remote_files` | Telegram storage | `storage_remote/store.py` | migration 0009; one row per stored file (`kind` file/run/db_backup), `chunks` JSON = message id, Telegram file_id, nonce per 19 MiB chunk; `local_state` evicted/local for run archives |
| `ingest_state` | knowledge | connectors | incremental watermarks (Notion) |
| `memories`, `memories_fts`, `memory_sources` | personal memory | `memory/semantic/store.py` | status: active · proposed · conflict · superseded · forgotten · closed; `supersedes` = lineage |
| `memories.valid_from` / `valid_until` | personal memory | `memory/semantic/store.py` (`set_validity`) | migration 0021; recall leaves a memory out before / after its window, unless the question is about the past (M32) |
| `terms`, `term_labels`, `term_links` | business vocabulary | `vocab/store.py` | migration 0020; one official name + synonyms per term, `scope` like memories, status active · proposed · retired, `schema_version`; links = a document tagged with a term (`mentions`) or a named relation, `provenance` EXTRACTED · INFERRED |
| `decisions` | personal memory | `memory/semantic/decisions.py` | migration 0013; conclusion + assumptions + flips_if + review_on; status open (a run's draft) · decided · reviewed; `lesson_memory_id` = the outcome memory |
| `unknowns` | personal memory | `memory/semantic/unknowns.py` | migration 0022; question, category, `decision_id`, evidence needed, cheapest test, `due_on`; status open · later · answered · parked; finding + outcome (proceed · change · stop) + `next_task_id` (M35) |
| `work_records`, `rubric_verdicts` | experience | `memory/episodic/work.py` | migration 0023; one record per finished run (outcome passed · accepted · done; verdicts, files, decisions, `document_id` in collection `work`); every verification's and `kbos grade`'s rubric verdict (M37) |
| `skill_promotions`, `owner_model_changes` | learning | `memory/procedural/skills.py`, `memory/semantic/owner_model.py` | migration 0024; a skill's shape, source runs, status (proposed · active · retired), uses; owner-model proposals with evidence, approved · rejected, append-only (M38) |
| `events.scope`, `insights.scope` | brain of brains | `brains/scope.py`, `runtime/events.py`, `storage.activity`, `memory/loop/consolidate.py` | migration 0025; the deepest brain an event or insight belongs to (`project:<name>[/<folder>]`, `client:<name>`); NULL = the whole brain only (M40) |
| `skills`, `skill_versions` | skills | `memory.save_skill` | only `approved=1` versions are recalled |
| `runs` | run records | `runtime/scheduler.py` | status + stage + budget/tokens/cost + repairs |
| `tasks` | run records | `runtime/scheduler.py` | lease_owner/lease_expires_at/heartbeat_at; question/answer for awaiting_input |
| `events` | run records | `runtime/events.py` | integer id = SSE id for replay |
| `people` | board | `board/` | migration 0014; you (owner), agents (persona; '' = external AI over MCP), people (member · viewer); `token_hash` = sha256 of a board-only token |
| `board_tasks` | board | `board/` | inbox · next · doing · waiting · done; `labels` JSON (agent-ready, waiting-on:<name>, waiting-external); `run_id` set once at dispatch |
| `board_tasks` (0015) | board | `board/` | + `deliverable`, `rubrics` (JSON), `origin` (insight:/decision:/run:), `memory_id` (what Done taught the brain), `decision_id` |
| `board_comments` | board | `board/` | the card's thread: comment · status · result · system |
| `approvals` | run records | `runtime/scheduler.py` | spec approval, accept-report decisions |
| `artifacts` | run records | `runtime/artifacts.py` | index of files under `data/runs/<run>/` (spec, evidence, report, verification, manifest, html) |
| `checkpoints` | run records | `runtime/ctx.py` | turn-loop state per task; enables crash resume |
| `idempotency` | tools | `tools/calendar.py`, integrations | external writes happen once |
| `calendar_events` | tools | `tools/calendar.py` | local calendar (+ mirror of Google-created events) |
| `eval_runs`, `eval_results` | evals | `evals/runner.py` | quality, tokens, latency, cost per case |
| `world_people`, `world_orgs`, `world_aliases`, `world_identifiers`, `world_meetings`, `world_meeting_people`, `world_actions`, `world_interactions`, `world_proposals` | world | `world/store.py` | the people in your work and what's owed both ways (M73); the owner writes, everything else is proposed |

## Retention
`factory/config/policies/retention.yaml`, applied by `kbos maintenance`. Backups: copy `data/` while the app is stopped, or
`sqlite3 data/kbos.sqlite ".backup data/backup.sqlite"` while running.
