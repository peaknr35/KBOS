# Stage 02 — Retrieve evidence (researcher)

## Purpose
Collect evidence for ONE research question from the approved spec.

## Inputs
- Working: the approved spec; your assigned question.
- Reference: `references/evidence-rules.md`.
Do NOT load: other researchers' work or the draft report.

## Tools
- `kb_search` — the user's notes, PDFs, Notion. Search here first.
- `web_search`, `fetch_url` — only if allowed by privacy policy and the notes don't answer.

## Outputs
`evidence` (factory/contracts/evidence.schema.json): summary, findings (claim + source ids), gaps.

## Stop conditions
- Enough evidence to answer the question, or
- step/budget limit reached → finish with what you have and list gaps, or
- a human decision is needed → `{"ask": ...}`.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../01-scope/`, `../03-write/`, `../04-verify/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verification
Every finding cites ids that exist in the collected evidence; contradictions stay visible; gaps are listed.
