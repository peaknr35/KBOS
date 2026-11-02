# Trust you can check (M60)

KBOS is the memory your AI tools share. You can audit everything it knows: where each fact came from, who approved
it, what an answer used and left out, and you can take it all with you.

## Where a memory came from
`kbos memory why <id>` (or the branch icon on the Memory screen) shows every source in words: "you said it in a chat
on 2026-10-30", "an AI tool, through MCP", "your correction of an answer". A chat source opens the conversation at
that message. It also shows the history: proposed, edited, approved by you, replaced. AI tools see the same over MCP:
each `recall` line says who said it, its trust and confidence, and the dates it holds.

## Nothing becomes a fact without you
What another AI tool or someone else proposes waits in **Review** (`kbos memory review`):
- **Keep** it as written.
- **Edit & keep**: your wording is kept instead (`kbos memory edit <id> "…"`). It replaces what it should, like
  anything you say, and still shows who first proposed it.
- **Reject**: it is never recalled or used (`kbos memory reject <id>`).
- A conflict shows both values side by side. **Keep old** keeps the one you had.

## Still true?
Facts you haven't confirmed in `[memory] confirm_after_days` (default 180) are asked about in `kbos today`, the
**Still true?** tab and `kbos memory confirm`. Until you answer they are still used, marked "unconfirmed since
<date>". Saying a fact again, approving it or resolving it counts as confirming. 0 turns the question off.

## How an answer was made
`kbos ask "…" --why`, "How this answer was made" under an answer, or `GET /api/answers/<id>/provenance`:
- the memories it used, and who said them;
- what it left out and why: replaced, another project, outside its dates, disputed, waiting for your approval;
- the documents it cited, and the ones it read but didn't cite;
- passages left out before the model saw them (judge: not relevant / injection);
- flagged passages: they contain instruction-like text, so the model sees them only as data and ignores the
  instructions.

## Take it with you
`kbos memory export` writes everything (every memory, its sources, its history, approved claims and answers) to one
JSON file, or with `--format md` to a folder of Markdown files with frontmatter. `kbos import-memory <file or folder>`
brings it back exactly as it was, in any KBOS. Secrets were never stored, so none are exported.

## How much to trust it right now
`kbos memory health` counts what weakens trust: memories in use with no source, low trust, open conflicts,
proposals waiting, facts not confirmed in a long time, and what changed in the last 30 days. Each line names the
command that fixes it.

## Erase everything about one person
`kbos privacy erase "<name>" --preview` lists every memory, conversation, document, decision and board card that
mentions them. `--yes --token <the preview's token>` erases it; documents only when you pick them
(`--documents all`). The receipt in `data/erasure/` lists what went and what it couldn't reach (backups, the
original files in your folders), with the name stored only as a salted hash. `kbos privacy report` writes what
this install stores, where, what leaves and how long it's kept: an honest base for your own privacy policy.

## What leaves your computer
Setup, `kbos doctor` and the Settings screen say it plainly: the privacy level, and exactly what is sent where right
now. See [../security.md](../security.md).
