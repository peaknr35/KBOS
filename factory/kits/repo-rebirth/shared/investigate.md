# Investigations (Layer 3 reference)

Use when the user asks how a feature works in something they have: an app folder, `.asar`,
installed Electron app, archive (.zip/.apk/.ipa/.tar.gz), native binary, GitHub repo, or website.

## Run
`rrs.py investigate <target> "<question>" [--project <their project>] [--runtime --probe <text>]`
Over MCP the same thing is `investigate_feature`. Nothing in the target is executed. `--runtime` (websites
only) runs the page in a sandboxed browser, needs the user's opt-in, and is refused if the page's scripts scan RED or YELLOW.

## Read the result
- `summary`: one-paragraph answer. `explanation`: sentences, each with evidence IDs.
- Claims are typed. **observed** = seen in the bytes or the browser. **inferred** = what that usually means
  (library or API meaning, SQL semantics). **unknown** = not established; `unknowns[].next` says how to settle it.
- `checklist`: seven questions (entry, handler, boundary, data, core logic, output, limits), each answered, partial or unresolved.
- `verification.ok` must be true before you rely on a citation. `inv verify <id>` re-checks later.
- The safety verdict sits in `safety`. RED only because of `.node` add-ons is normal for Electron apps.

## Explain it to the user
Lead with the summary in plain words. Then walk the trace in order, citing IDs (E3). Show screenshots
if there are any. List what's unknown and the next probe. Define the jargon you use (the report has a glossary).

## Build it for them
Follow `recreate.md`. It describes behaviour, not code. Write the acceptance tests first, then implement in
their stack. Never copy code, identifiers, UI text or assets from the target; `rename` lists the names to avoid.
Its `clean_room.pass` must stay true.

## History
`inv list` (grouped by target) · `inv show <id> [--evidence E3]` · `inv rerun <id>` (diff after an update) ·
`inv diff <a> <b>` · `inv export <id> --out x.zip` · `inv log <id>` (hash-chained ledger) · `inv note <id> "text"`.
