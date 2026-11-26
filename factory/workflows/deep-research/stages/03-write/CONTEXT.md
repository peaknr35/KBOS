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

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../01-scope/`, `../02-retrieve/`, `../04-verify/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verification
Every [S#] resolves to the packet; every requirement in the spec is addressed.
