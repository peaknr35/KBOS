---
id: M17
title: Project graphs (graphify)
status: review
updated: 2026-10-26
---
# M17 — Project graphs (graphify)

## Goal
Point KBOS at any project folder and get a queryable knowledge graph of it, small-scale and local-first: code across
many languages, docs, SQL, shell, PDFs, images and media, with every edge labelled EXTRACTED or INFERRED.

## Deliverables
- `app/src/kbos/graphify/`: walk, per-kind extractors (ast, tree-sitter with a regex fallback, SQL, shell, docs), resolver,
  per-file cache, networkx analysis, `GRAPH_REPORT.md`, offline `graph.html` (viewer built from `app/web/src/graphview/`)
- `kbos graphify <folder> [--infer --max-cost --no-project-copy --name --exclude]`, `kbos graph explain|path|ask|list`
- MCP `graph_list`, `graph_explain`, `graph_path`, `graph_ask`; `.claude/commands/graphify.md`
- `--infer`: capped, cached model layer (concepts, explains/implements/depicts/related_to), images through vision
- outputs in `data/graphs/<name>/` and `<folder>/graphify-out/`; contract `factory/contracts/graph.schema.json`

## Acceptance test
- `quality/tests/unit/knowledge/test_graphify.py` passes: typed edges with provenance on a mixed-language fixture, secrets and
  ignored folders never read, re-runs parse only changed files, explain/path/ask, `--infer` validation + cap + cache, MCP tools.
- `kbos graphify .` on KBOS itself builds in seconds; `kbos graph path routes_chat answer_stream` returns the real chain.

## Later
- Audio/video transcription into the graph; a Graph screen in the dashboard; embeddings for `ask`.
