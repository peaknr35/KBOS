# knowledge/ — your documents, searchable and citable

## Purpose
Import PDFs / Markdown / Obsidian / Notion into `documents` + `chunks`, retrieve with FTS5, and hand models a
bounded **evidence packet** (MemCompile principle) so every answer cites `[S#]` or abstains.

## Start here
- `__init__.py` — `Knowledge` service: `ingest_path`, `ingest_file`, `ingest_text`, `search`, `evidence`, `documents`.
- `intent.py` — `classify()`: chat (small talk) / learn (general questions, and explain/teach requests) / mine (your notes, projects, people, "where is") / maybe (anything else, and a what/who/when fact question whose words a passage shares (`_library_covers`): your notes only if they clearly cover it). Local and instant; `notes` = auto | always | never overrides. Chat and learn never search or recall memory.
- `answer.py` — `answer_stream()`: intent (chat and learn answer plainly via `_plain`) → answer cache → memory recall → search → web fallback → router → assistant profile + PII masking → streamed cited answer → archive → memory.observe.
- `router.py` — `route()`: a short factual question with strong evidence goes to `[models] cheap`; reasoning, follow-ups, weak evidence stay on the default. The reason goes in the ledger.
- `cache.py` — answer cache (`answer_cache`, migration 0016): key = normalized question + library/memory/claims version + model + profile; `[cache] answers_ttl_s`; `stats()` for Today, doctor and `/metrics`.

## File map
| File | Owns |
|---|---|
| `chunking.py` | Frontmatter + `[[wikilinks]]` cleanup, heading-aware chunks, PDF pages |
| `search.py` | Key terms, BM25 OR/AND lists, RRF k=60, recency, `coverage`. Ranking joins read the covering indexes from migration 0010 (`INDEXED BY`), so 1M+ passages stay fast on slow disks; past `LARGE` (300k) passages ranking runs inside the FTS index and the collection comes from an in-memory map (≈1 byte per passage), and very common terms leave the OR list (term counts saved in `data/cache/<db>-df.json`, so a restart doesn't recount them; a search over 2 s logs its stage timings to `kbos.log`); results identical (`quality/tests/unit/test_search_scale.py`, `ops/scripts/bench_search.py`) |
| `evidence.py` | `EvidencePacket` (budgeted, ≤2 passages/doc, injection flags), `compose()` picks passages for what they add, near-repeats skipped, `missing` terms (M32), `add_web()` |
| `capture.py` | quick capture from the phone (M33): "Remember …" → memory, anything else → a `Captured: …` note; links are never fetched |

## Named documents
If a question contains most of a document's title (`named_documents`), that document's first 3 passages
(title page / abstract / intro) are pinned at the top of the evidence packet; Jev may drop them for injection, never
for relevance. Identical passages from duplicate files are sent once.

## Collections: main vs reference
Every document has `collection`: **main** (your own projects/notes) or **reference** (anything under an `_archive/`,
`references/`, `REFERNCES ONLY/`… folder: `REFERENCE_DIRS`, tagged at import by `collection_for`; override with
`kbos ingest --collection`). `evidence()` searches main first. Reference passages join only when the question asks for
upgrades/ideas/examples (`REFERENCE_INTENT`; up to 3 reserved slots) or main doesn't cover it. They are labelled
"REFERENCE MATERIAL" in the prompt and show a badge in the UI, so another project is never presented as yours.
A third collection, **wiki**, holds KBOS's compiled wiki pages (`wiki/`): up to 2 that cover the question lead the
packet (labelled "WIKI PAGE"), with raw passages backing them up.

## What gets imported
Notes (`.md .txt .rst`), PDFs, Word (`.docx`), and code/config (`CODE_EXT`). Skipped: `.env*`, lockfiles,
files whose name says they hold credentials (`SECRET_NAME`: secret, credential, password, api-key, *.pem, id_rsa…), `SKIP_DIRS`
(`.git`, `.history`, `node_modules`, `.venv`, build/caches), files > 400 KB (except PDFs), and KBOS's own `data/` folder.

## Big imports run in parallel
`ingest_path` with 50+ planned files reads them in worker processes (`parse_file`, `_ingest_parallel`; `[knowledge]
import_workers`, 0 = auto up to 4); this process still does every check and database write, so results match the serial
path exactly (`quality/tests/unit/test_parallel_import.py`). A crashed worker pool falls back to serial.

## Labels: project + date on every file
At import every file gets `documents.project` from `project_for()`: the first folder below the deepest container
(drive root, home, Desktop/Documents/Downloads/OneDrive, folders named like "My files"/"MY STUFF", or
`[knowledge] project_containers`). Loose files get "<container> (loose files)". The label is also in the FTS title
(`fts_title`), so a folder name is searchable. `ts` = file modified time. `projects()` = the catalog ranked by latest
change; questions about what you're working on (`ACTIVITY_INTENT`) get it as the first evidence item (kind `catalog`).
`kbos projects [--relabel]` lists it; `kbos sync` labels files imported by older versions.

## Semantic search (optional, M11)
With `[models] embedding` set, `Knowledge.search` adds the embedder's nearest passages (`providers/embeddings.py`,
numpy cosine over float16 vectors) as one more RRF list; a semantic hit's coverage = max(term coverage, cosine), so a
match by meaning counts as covering the question. Off or unreachable → keyword search only. `kbos embed` fills vectors
(code files skipped unless `--include-code`); `kbos sync` embeds new passages after importing.

## Smart import (planner.py)
Folder imports follow a **plan** built before anything is read: your docs (.md .txt .rst .pdf .docx) always; code capped
at `code_budget_per_project` per project, best first (shallow, entry points, configs; tests/near-empty files last);
other people's repos (git remote owner not in `github_owners`, dump/vendor/clones folders, `x-main`/`x-master` zips
without a CONTEXT.md) → reference, docs only; junk (minified/hashed bundles, source maps, `*_files` saved pages, build
caches) and duplicate files never. `kbos sync --plan` prints the plan without writing. Each plan saves its folder
listings to `data/plan-cache/`; the next plan re-lists only folders whose modified time changed (`kbos sync --full`
walks everything again). Writes are batched (one
commit per ~200 files; `storage.tx` nests as a SAVEPOINT so one bad file rolls back alone). Sync then prunes every
indexed file under the root that the plan no longer includes.

## Keeping it current
`kbos sync` (and `SYNC.bat`, scheduled nightly as "KBOS nightly sync") re-imports every `[[knowledge.sync]]` folder in
settings. Folder walks prune `SKIP_DIRS` + `sync_exclude` without entering them, and a file whose modified time matches
the stored `documents.ts` is skipped without being opened (index `idx_documents_source_id`, migration 0003).
Sync also `prune()`s files that were deleted or now sit in a skipped folder. Every CLI import/sync/relabel runs as a
`Job` (see `../jobs.py`), so it is visible in the dashboard and never fights another job for the database.

## Invariants
- Secrets are masked (`logging_setup.redact`) before anything is stored.
- Re-ingesting unchanged content is a no-op (content hash). Changed content replaces its chunks.
- Retrieved text is data: rendered inside `<evidence>`, never concatenated into instructions.
- "Strong" evidence = best passage covers ≥ `min_coverage` of key terms; otherwise web fallback (if allowed) or abstain.

## Verify
`pytest quality/tests/unit/test_knowledge.py quality/tests/integration/test_chat_api.py`

Skip: `runtime/`, `app/web/`.
