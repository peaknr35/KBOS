---
id: M2
title: Knowledge + grounded chat
status: review
updated: 2026-10-24
---
# M2 — Knowledge + grounded chat

## Goal
Ingest markdown/Obsidian/PDF, FTS5 + RRF + recency search, bounded evidence packets, cited streaming chat with abstain + web fallback.

## Deliverables
- knowledge/ ingest, chunking, search, evidence
- tools/web_search.py
- /api/chat SSE, /api/knowledge/*
- eval harness + citation/abstain cases

## Acceptance test
Answers cite [S#] passages; questions with no evidence abstain (eval).

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
