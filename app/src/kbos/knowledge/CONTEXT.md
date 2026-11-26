# knowledge/ — your documents, searchable and citable

## Purpose
Import PDFs / Markdown / Obsidian / Notion into `documents` + `chunks`, retrieve with FTS5, and hand models a
bounded **evidence packet** (MemCompile principle) so every answer cites `[S#]` or abstains.

## Start here
- `__init__.py` — `Knowledge` service: `ingest_path`, `ingest_file`, `ingest_text`, `search`, `evidence`, `documents`.
- `intent.py` — `classify()`: chat (small talk) / learn (general questions, and explain/teach requests) / mine (your notes, projects, people, "where is") / maybe (anything else, and a what/who/when fact question whose words a passage shares (`_library_covers`): your notes only if they clearly cover it). Local and instant; `notes` = auto | always | never overrides. Chat and learn never search or recall memory.
- Semantic similarity counts as covering the question only at `[knowledge] semantic_strong` (0.78) or above; below it, it
  still helps ranking. The semantic list keeps each document's best passage (`_best_per_document`). Wiki pages back up
  your own passages instead of leading when those already cover the question; compiled lines whose figures or quotes no
  source states go to the page's `unverified_claims`, not its body (`wiki.compile.verified`).
- `answer.py` — `answer_stream()`: intent (chat and learn answer plainly via `_plain`) → answer cache → memory recall → search → web fallback → router → assistant profile + PII masking → streamed cited answer → archive → memory.observe.
- `router.py` — `route()`: a short factual question with strong evidence goes to `[models] cheap`; reasoning, follow-ups, weak evidence stay on the default. The reason goes in the ledger.
- `cache.py` — answer cache (`answer_cache`, migration 0016): key = normalized question + library/memory/claims version + model + profile; `[cache] answers_ttl_s`; `stats()` for Today, doctor and `/metrics`.

## File map
| File | Owns |
|---|---|
| `icm.py` | ICM on ingest (M75): each file's role (catalog, contract, factory, product, dead), the folder map, `router.md` and a draft CONTEXT.md per folder under `<data>/icm/<folder>/`, document labels (`icm_role`, `icm_folder`), a conservative move plan, `apply` one folder group and `undo`. Never writes into the owner's folders except `apply`, which runs only from `kbos icm apply` |
| `chunking.py` | Frontmatter + `[[wikilinks]]` cleanup, heading-aware chunks, PDF pages |
| `search.py` | Key terms, BM25 OR/AND lists, RRF k=60, recency, `coverage`. Ranking joins read the covering indexes from migration 0010 (`INDEXED BY`), so 1M+ passages stay fast on slow disks; past `LARGE` (300k) passages ranking runs inside the FTS index and the collection comes from an in-memory map (≈1 byte per passage), and very common terms leave the OR list (term counts saved in `data/cache/<db>-df.json`, so a restart doesn't recount them; a search over 2 s logs its stage timings to `kbos.log`); results identical (`quality/tests/unit/knowledge/test_search_scale.py`, `ops/scripts/bench_search.py`) |
| `evidence.py` | `EvidencePacket` (budgeted, ≤2 passages/doc, injection flags), `compose()` picks passages for what they add, near-repeats skipped, `missing` terms (M32), `weak_reason` (a name the question asks about that no passage mentions makes it weak), `add_web()` |
| `answer_checks.py` | `check()`: deterministic checks on a finished answer (unknown citation ids, uncited specific paragraphs, quotes no passage contains, numbers no source states); in the answer trace and the `done` event |
| `summary.py` | rolling conversation summary (M59): older turns folded by the cheap model after an answer (background), put in front of the last 6 messages by `answer._history`; table `conversation_summaries` (migration 0037) |
| `provenance.py` | how an answer was made (M60): memories used and who said them, memories and passages left out with the reason, documents cited and read; stored in the trace, sent in `done`, `kbos ask --why` |
| `approved.py` | approved answers (M57): answers you signed off, matched by key terms, served before searching while their sources are unchanged (`stale`), approved only by a person |
| `dates.py` | dates written in passages as spans (`dates_in`) and the time a question asks about (`time_span`), M56: `chunk_dates` (migration 0034), filled at import, boosted by `_by_date` in `__init__.py`, shown as `(says <date>)` in evidence; `kbos index-dates` for older documents |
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
path exactly (`quality/tests/unit/knowledge/test_parallel_import.py`). A crashed or hung worker pool (nothing finishes in `PARSE_SECONDS`)
is stopped; the files in flight are each re-read alone with a time limit (`_parse_isolated`), and one that hangs or crashes
the reader is set aside in `data/ingest-quarantine.json` until it changes (`kbos doctor` lists them). PDFs/Word files over
`MAX_BINARY_BYTES` are skipped, PDFs stop at `MAX_PDF_PAGES`; wiki front matter refuses YAML aliases (`wiki.load_front`).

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
One `evidence()` call embeds the question once and scans the vectors once (`QueryVector`), shared by its 3 to 4
collection searches; `answer_stream` runs memory recall and `evidence()` in a worker thread (`asyncio.to_thread`, its
own database connection), so a slow embedder or a big scan never blocks other requests
(`quality/tests/unit/knowledge/test_ask_path.py`, `quality/tests/integration/test_chat_api.py`).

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

## Dates and an empty library (M56)
A question with a time ("in March", "last year", "Q3 2025") multiplies the score of passages dated in that span by
`DATE_BOOST` and labels them; no time in the question changes nothing. With no `main` document imported, the evidence
says so (`EvidencePacket.empty_library`) and chat tells you how to add a folder. Measured by the eval case
`retrieval-recall` (fixtures in `quality/evals/fixtures/`).

## Invariants
- Secrets are masked (`logging_setup.redact`) before anything is stored.
- Re-ingesting unchanged content is a no-op (content hash, plus the same title and metadata: a rename or a front-matter
  edit re-indexes, M74). Changed content replaces its chunks. Lone UTF-16 surrogates become U+FFFD (`fix_surrogates`).
- Retrieved text is data: rendered inside `<evidence>`, never concatenated into instructions.
- "Strong" evidence = best passage covers ≥ `min_coverage` of key terms; otherwise web fallback (if allowed) or abstain.

## Work here (the contract)
- **Load:** this file, then the one module (`__init__.py` import, `search.py`, `evidence.py`, `answer.py`).
- **Skip:** `runtime/`, `app/web/`, `memory/` internals.
- **Process:**
    1. Reproduce with a small document in a test (`test_knowledge.py`).
    2. Change the module; keep evidence wrapped and cited.
    3. Run Verify, then `kbos eval run --provider stub --only knowledge`.
- **Outputs:** code plus a test; an eval case in `quality/evals/cases/` when answer behaviour changes.
- **Human check:** A person asks one real question and checks every [S#] against its passage, and that it says "I don't know" when the files don't answer.
- **System role:** Holds the passages stock (about 1.1M) and the vector cache in RAM. Loop: question → retrieval → answer → feedback. The weak-match and wasted-context signals are shown, but don't feed back into ingestion yet.

## Verify
`pytest quality/tests/unit/knowledge/test_knowledge.py quality/tests/integration/test_chat_api.py`

Skip: `runtime/`, `app/web/`.
