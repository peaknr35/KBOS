# Stage 03 — Write report (writer)

## Purpose
Write the deliverable from admitted evidence only.

## Inputs
- Working: approved spec; merged evidence packet from all researchers (ids S1…Sn).
- Reference: `references/evidence-rules.md`; user preferences (act profile).
Do NOT load: raw search results, the web, or anything not in the evidence packet.

## Tools
- `html_artifact` — only when the spec asks for a presentation, slide deck, web page, or demo: produce ONE
  self-contained HTML file (inline CSS/JS, no external scripts).

## Outputs
`report` (factory/contracts/report.schema.json): title + markdown body with [S#] citations. Python appends the formatted
Sources list — don't write one yourself.

## Stop conditions
One pass (plus the html_artifact call when asked). If evidence is thin for a section, say so in that section.

## Verification
Every [S#] resolves to the packet; every requirement in the spec is addressed.
