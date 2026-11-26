# wiki/ — the LLM-maintained wiki

## Purpose
Karpathy's "LLM Wiki" pattern: instead of re-deriving answers from raw chunks every time, KBOS reads each source
**once** and compiles it into interlinked markdown pages (source summaries, projects, entities, concepts) that it keeps
current. The brain dashboard is the graph view; the folder also opens fine in Obsidian.

## Three layers
| Layer | Where | Who writes it |
|---|---|---|
| Raw sources | `documents`/`chunks` (knowledge/) | you import; never modified |
| The wiki | `settings.wiki_dir` (default `KB OS/`): `sources/ projects/ entities/ concepts/ answers/ overviews/` | KBOS |
| The schema | `<wiki>/SCHEMA.md` (copied from `factory/config/wiki/SCHEMA.md` on first use) | you + KBOS |

## File map
| File | Owns |
|---|---|
| `__init__.py` | `Wiki`: page files (YAML frontmatter + body), `[[link]]` resolution, backlinks, `index.md` (generated, no model call), `log.md` (append-only `## [date] op \| title`), graph, lint, `file_answer` |
| `compile.py` | `compile_document`: one model call per source → JSON pages → files; `candidates` (uncompiled or changed sources) |
| `layout.py` | The vault's ICM layer (`kbos wiki layout`, and every index rebuild): `AGENTS.md` router + `CLAUDE.md` pointer, one `CONTEXT.md` per type folder (job, writer, most-linked pages), `index.md` hub over `<folder>/_index/<letter>.md` shards, `log.md` trimmed with full history in `log/YYYY-MM.md`, `clean_title`, reserved-name guard. Wording: `factory/templates/vault/` |

## Invariants
- Compiling costs tokens, so it only runs when asked (dashboard Wiki screen / reader button, `kbos wiki compile`).
  Unchanged sources are skipped via `source_hash` in the source page's frontmatter.
- The model proposes pages as JSON; code validates them and does every file write. Source text sits in `<source>`, as data.
- Every page is also indexed into knowledge as collection `wiki` (source `"wiki"`); a source page compiled from
  reference material is indexed as `reference` so it keeps that label. Folder imports skip the wiki dir.
- Contradictions are kept and listed (page `## Contradictions` + log), never silently overwritten.
- Pages never move for the layout. Only `<type>/*.md` files are pages: `CONTEXT.md`, `_index/`, `log/` and any
  reserved name are not (a page that would be called `context.md` is saved as `context-page.md`).
- Titles are one clean line of at most 120 characters (`clean_title` on every write; `kbos wiki fix-titles` for old
  pages, which also rewrites links to them). Backups before either: `data/backups/vault-<time>/`.
- Each compile logs a `usage` event (persona `wiki`) and a `wiki` event, so cost shows in the brain.

## Work here (the contract)
- **Load:** this file, then `__init__.py` (pages, links, index) or `compile.py` (one source → pages) or `layout.py` (the vault's guides).
- **Skip:** the vault itself (`KB OS/`: find pages by search, never by listing); `runtime/`, `app/web/`.
- **Process:**
    1. Reproduce on a temp vault in `test_wiki.py` (never the real one).
    2. The model proposes pages as JSON; code validates and writes. Keep it that way.
    3. Anything that rewrites pages backs up first (`data/backups/vault-<time>/`). Run Verify.
- **Outputs:** code plus a test; never hand-edited vault pages.
- **Human check:** The owner opens two compiled pages in the Wiki screen: each claim links to its source, and a contradiction is listed, not silently overwritten.
- **System role:** A stock of compiled pages (about 14k) built from sources. Compiling costs tokens, so it only runs when asked: an owner-triggered loop. `source_hash` is the balancing check that skips unchanged sources. Pages aren't re-checked when their sources change meaning: an open loop.

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/knowledge/test_wiki.py quality/tests/unit/knowledge/test_vault_layout.py`

Skip: `runtime/`, `app/web/`.
