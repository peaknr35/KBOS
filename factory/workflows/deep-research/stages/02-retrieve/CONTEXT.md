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

## Verification
Every finding cites ids that exist in the collected evidence; contradictions stay visible; gaps are listed.
