# app/src/kbos/graphify/extract — one file in, its facts out

## Purpose
Each extractor reads ONE file and returns plain-dict facts (cached by the file's hash): `nodes` it defines, `edges` it
settles alone (`defines`, `contains`, `defines_table`), and `refs`, the names it uses, which `../resolve.py` turns into
edges once every file is known. No network, no model, no database.

## File map
| File | Reads | Refs it emits |
|---|---|---|
| `__init__.py` | dispatch by kind; `sql_uses` (tables a SQL text reads/writes); skips minified bundles | — |
| `python.py` | `.py`/`.pyi` via `ast`; `.ipynb` code cells | `import`, `call`, `inherit`, `table` |
| `treesitter.py` | JS/TS/TSX, Go, Rust, Java, C#, Ruby, PHP, C/C++, Kotlin, Swift, Scala, Lua (tree-sitter-language-pack `process()`); regex fallback without a grammar | `import_path`, `call`, `table` |
| `sql.py` | CREATE TABLE/VIEW, REFERENCES, FROM/JOIN/INTO/UPDATE | `table` (mode reads/writes/references) |
| `shell.py` | `.sh` `.ps1` `.bat`: scripts run, programs called | `run`, `command` |
| `docs.py` | md/rst/txt, PDF, Word, HTML: `##` sections, links, `[[wikilinks]]`, paths and code names in backticks | `link`, `wikilink`, `mention_path`, `mention_name` |

## Invariants
- Never raises: a file that can't be parsed returns a `note` (listed in GRAPH_REPORT.md).
- Never stores file text: only names, paths, line numbers and a one-line summary (docstring / first heading / title).
- Changing any file here changes the cache key, so the next build re-parses everything.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_graphify.py`
