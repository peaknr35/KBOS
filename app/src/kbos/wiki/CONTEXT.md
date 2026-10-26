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

## Invariants
- Compiling costs tokens, so it only runs when asked (dashboard Wiki screen / reader button, `kbos wiki compile`).
  Unchanged sources are skipped via `source_hash` in the source page's frontmatter.
- The model proposes pages as JSON; code validates them and does every file write. Source text sits in `<source>`, as data.
- Every page is also indexed into knowledge as collection `wiki` (source `"wiki"`); a source page compiled from
  reference material is indexed as `reference` so it keeps that label. Folder imports skip the wiki dir.
- Contradictions are kept and listed (page `## Contradictions` + log), never silently overwritten.
- Each compile logs a `usage` event (persona `wiki`) and a `wiki` event, so cost shows in the brain.

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/test_wiki.py`

Skip: `runtime/`, `app/web/`.
