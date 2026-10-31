---
id: M45
title: Diff impact, symbol lookup, review seats
status: review
updated: 2026-10-30
---
# M45 — Impact, symbols and review seats

## Goal
Know what a change touches before shipping it (Understand-Anything), let agents find code by name instead of reading
files (Serena), and review a build plan from four angles (gstack).

## What changed
- **`graphify/query.py` `impact`:** from the changed files (default `git diff` + new files), walk real edges (imports,
  calls, inherits, docs, tables; not "contains"), grouped by hops, with the tests to run. `kbos graph impact`, MCP
  `graph_impact`.
- **`symbols`:** `kbos graph symbol <name>`, tool `find_symbol` (coder, analyst), MCP `find_symbol`.
- **Council seats** `ceo-review`, `eng-manager`, `qa-lead`, `release-engineer`; `kbos council "<plan>" --ship`.

## Done when
- [x] Impact lists users one and two hops out and the tests; symbols give file:line and used-by.
- [x] Tests `test_build_workflow.py`; eval `graph-impact-follows-users`.
