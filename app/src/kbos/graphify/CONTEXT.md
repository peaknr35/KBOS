# app/src/kbos/graphify — project folder → queryable knowledge graph

## Purpose
`kbos graphify <folder>` maps a whole project (code in many languages, docs, SQL, shell, PDFs, images, audio/video)
into one graph of typed nodes and typed edges, every edge labelled EXTRACTED (the file says so) or INFERRED (a name
match or a model's guess, with a confidence). Then `kbos graph explain|path|ask` and the MCP `graph_*` tools answer
from it instead of re-reading files. Local and exact by default; the model layer is opt-in (`--infer`).

## Start here
- `__init__.py` — `build()`: walk → extract (cached by file hash) → resolve → wiki links → infer → analyze → write
- `resolve.py` — the provenance rule: when an edge is EXTRACTED vs INFERRED

## File map
| File | Owns |
|---|---|
| `__init__.py` | `build`, output paths, per-file cache, KBOS wiki `documents` edges, `find_graph` / `list_graphs` (`data/graphs/index.json`) |
| `model.py` | `Node`, `Edge`, `Graph` (dedupe, save/load graph.json), node kinds and edge types |
| `walk.py` | which files go in and their kind (knowledge skip rules + `.gitignore` + secret names + media types) |
| `extract/` | one extractor per kind, each returns facts for ONE file: `python.py` (ast), `treesitter.py` (JS/TS, Go, Rust, Java, C#, Ruby, PHP, C/C++… via tree-sitter-language-pack, regex fallback), `sql.py`, `shell.py`, `docs.py` (md/rst/txt/PDF/Word/HTML) |
| `resolve.py` | turns facts into nodes + edges: imports, calls, inheritance, tables, scripts run, links, mentions |
| `infer.py` | `--infer`: cheap model per file / image → concepts + INFERRED links; capped, cached, validated |
| `analyze.py` | networkx: Louvain communities (seed 42), hubs, surprising cross-community links, orphans |
| `report.py` | `GRAPH_REPORT.md` |
| `html.py` + `viewer.js` | `graph.html`: one offline page; `viewer.js` is BUILT from `app/web/src/graphview/main.ts` (`npm run build:graphview`) — never hand-edit |
| `query.py` | `explain`, `path`, `ask` + their text forms (CLI, MCP, `/graphify`); `impact` (M45: what a change touches, real edges only, tests called out) and `symbols` (M45: find code by name) |

## Inputs → outputs
A folder → `data/graphs/<name>/{graph.json, GRAPH_REPORT.md, graph.html, cache.json[, infer-cache.json]}` and a copy of
the first three in `<folder>/graphify-out/` (skip with `--no-project-copy`). Schema: `factory/contracts/graph.schema.json`.

## May depend on / must not
- May use: `knowledge` (skip rules, PDF/Word readers), `wiki.slugify`, `providers`, `jobs` (only `infer.py`), networkx.
- Must not: write to the database or the wiki; import `api/` or `cli/`.

## Invariants
- No network and no model unless `--infer`. tree-sitter grammars download once on first use; offline → regex fallback, noted in the report.
- Secret-looking files, `.env*`, dependency/build folders, `.gitignore`d paths and KBOS's own data/wiki folders are never read.
- File text is scanned for names and links only; it is never stored, and in `--infer` it sits inside `<file>` as data.
  Model replies are validated: only known node names or the reply's own concepts become edges.
- EXTRACTED edges have confidence 1.0; INFERRED edges carry the reason/evidence that produced them.
- The per-file cache key includes a hash of `extract/*.py`, so a parser change re-parses everything.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which). If the task is in a subfolder (`extract/`), read that folder's guide next and stop reading here.
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge/test_graphify.py`

## Read next only if needed
- `docs/concepts/graph.md` — what the commands do, for people
Skip: `app/web/` (except `src/graphview/` when changing the viewer)
