# Stage 01 — Scope (director)

## Purpose
Turn the user's rough goal into a short, editable spec that workers can execute.

## Inputs
- Working: the goal text; recalled memory (preferences shape scope and format).
Do NOT load: the knowledge base or the web — scoping is about the question, not the answer.

## Tools
None. One structured reply.

## Outputs
`spec` (factory/contracts/spec.schema.json): title, objective, 2–4 research questions, deliverable format, constraints,
out-of-scope. Rendered to markdown for the human to approve or edit.

## Stop conditions
- Goal is too ambiguous to scope → `{"ask": "<one clarifying question>"}`.

## Verification
Python checks 1–4 questions exist and each is answerable (non-empty, < 300 chars).
