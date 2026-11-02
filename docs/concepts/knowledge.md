# Knowledge: your files, searchable and citable

## Importing
`kbos ingest <folder or file>` imports once; `kbos sync` re-imports every folder listed in settings (only new or
changed files). KBOS reads notes (`.md`, `.txt`), PDFs, Word documents, Notion (`kbos ingest notion`), Obsidian vaults
and code. It never imports `.env` files, lockfiles, files whose names say they hold credentials, dependency folders,
build output, or its own `data/` folder. Secrets that slip into a note are masked before anything is stored.

## Smart import (big drives)
Pointing KBOS at a whole drive shouldn't import a million files. The import planner (`kbos sync --plan` shows its
decisions without writing anything) keeps:
- **all your documents**;
- **code up to a budget per project** (`code_budget_per_project`, default 300), best files first: entry points,
  configs, shallow files before tests and near-empty ones;
- **other people's repositories** (a git remote owned by someone not in `github_owners`) as *reference* docs only;
- nothing from junk folders or exact duplicates.

## Projects
Every file is labelled with the project it belongs to: the first folder under a "container" (drive root, home,
Desktop, Documents, or folders you add to `project_containers`). That's how "what am I working on?" and the
Projects view (newest change first) work.

## Collections
- **main**: your own work. Searched first.
- **reference**: anything under `_archive/` or `references/` folders, and other people's repos. Used for ideas and
  examples, always labelled as reference so someone else's project is never presented as yours.
- **wiki**: pages KBOS wrote ([wiki.md](wiki.md)). They lead the evidence when they cover the question.

## Answers with sources
For each question KBOS recalls relevant memories, searches with full-text ranking (BM25 + rank fusion, optionally
blended with embeddings), and builds a small **evidence packet** (budgeted, at most two passages per document,
injection attempts flagged). The model must cite `[S1]`, `[S2]`… from that packet. If your notes don't cover the
question it searches the web (when enabled) or says it doesn't know, instead of inventing. With no documents imported
yet, it says so and how to add a folder, instead of a blank or a guess.

## Dates in your documents (M56)
At import each passage's written dates are indexed as spans ("2026-03-01" a day, "March 2026" a month, "Q3 2026" a
quarter; bare numbers are not dates). A question about a time ("what did the price sheet say **in March**", "last
year", "Q2", "in 2025") ranks the passages dated then higher, and the evidence says which date matched
(`(says 2026-03-01)`), so an old price sheet answers a March question and the current one answers "now". File times
are not used: a document written in May can be about March. Documents imported before M56 get their dates once with
`kbos index-dates` (resumable), or when they next change.

## How retrieval is measured
`kbos eval run --only retrieval-recall`: 22 staff questions over a made-up company's 8 documents
(`quality/evals/fixtures/`), scored on whether search finds the document that answers each one (recall@5, top-1, the
first evidence passage), not on a model's wording. Measured: 22/22 on all three; without the date index, top-1 is 21/22.

Exact rules: `app/src/kbos/knowledge/CONTEXT.md`.
