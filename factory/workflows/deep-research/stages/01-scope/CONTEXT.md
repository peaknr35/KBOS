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

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../02-retrieve/`, `../03-write/`, `../04-verify/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verification
Python checks 1–4 questions exist and each is answerable (non-empty, < 300 chars).
