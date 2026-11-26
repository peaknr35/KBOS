---
name: kb-wiki
description: KBOS wiki: read a wiki page, or search the wiki
argument-hint: "<page title or question> | open"
allowed-tools: mcp__kbos__wiki_page, mcp__kbos__search_knowledge
---

KBOS wiki: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `wiki` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the page ref or question.

## Process
- **Empty** → `mcp__kbos__wiki_page` with no ref (the index).
- **Text** → `wiki_page` with it as `ref`; no match → `search_knowledge` and list the closest pages.

## Outputs
- The page (or index sections), with its slug.
