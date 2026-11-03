# Project graphs (`kbos graphify`)

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["graph"]`: [add-ons.md](add-ons.md).

Point KBOS at any project folder and it maps the whole thing into one graph you can question: code across many
languages, docs, SQL, shell scripts, PDFs, Word files, images, and audio/video. Instead of grepping, you ask
"what is this", "how does A reach B", or a plain question, and get back the exact links with the file and line
each one came from.

```
kbos graphify .                      # build or update the graph of this folder
kbos graph explain "Services"        # one thing and everything linked to it
kbos graph path "routes_chat" "answer_stream"
kbos graph ask "what touches the users table?"
kbos graph list
```

In Claude Code, `/graphify .`, `/graphify explain X`, `/graphify path A B`, `/graphify ask …` do the same
(copy `.claude/commands/graphify.md` to `~/.claude/commands/` to use it in every project). Over MCP, any connected
assistant gets `graph_list`, `graph_explain`, `graph_path`, `graph_ask`.

## What you get
| File | What it is |
|---|---|
| `graph.json` | every node and edge (schema: `factory/contracts/graph.schema.json`) |
| `GRAPH_REPORT.md` | read this first: size, communities, hubs, surprising links, what wasn't read, questions to ask |
| `graph.html` | an offline 3D map: search, filter edge types, click a node to see its links and their evidence |

They are written to `data/graphs/<name>/` (KBOS's own copy) and to `<folder>/graphify-out/` (next to the project;
add `graphify-out/` to that project's `.gitignore` if you don't want it committed, or use `--no-project-copy`).

## Nodes and edges
Nodes: folders, files, classes, functions, methods, SQL tables and views, scripts and the commands they run,
external packages, doc sections, images, media, KBOS wiki pages about the files, and (with `--infer`) concepts.

Edges have a type (`contains`, `defines`, `imports`, `calls`, `inherits`, `defines_table`, `references_table`,
`reads_table`, `writes_table`, `runs`, `links_to`, `mentions`, `documents`, and with `--infer` `explains`,
`implements`, `depicts`, `related_to`) and a **provenance**:
- **EXTRACTED**: the file itself says so. An import that resolves to a project file, a call to a name the file
  defined or imported, a link to a path that exists, a foreign key. Confidence 1.0.
- **INFERRED**: a name matched somewhere else in the project, a SQL string in code, or a model's guess. It always
  has a confidence below 1 and the evidence that produced it, so check it before relying on it.

## Local first
Parsing happens on your machine: Python with the standard library, about 20 other languages with tree-sitter (each
grammar downloads once and is cached; offline, a simpler reader picks up imports and definitions and the report says
so). Re-running only re-reads files whose content changed. A big repo builds in seconds.

`--infer` adds a cheap model pass (the `[wiki]` model): for each file, most-connected first, it proposes the concepts
the file is about and links the parsers can't see. Images are sent to the model's vision input. It stops at
`--max-cost` (default $1), caches by file hash, and every edge it adds is INFERRED. Audio and video are file nodes
for now; transcription comes later.

Code: `app/src/kbos/graphify/` (see its `CONTEXT.md`).
