# Claude Code sessions: what you built with Claude, remembered

Every Claude Code session you've had becomes a document in KBOS, so you can ask "how did we fix the login bug?" or
"what did I decide about the importer?" months later. This page is about reading your sessions *into* KBOS. To let
Claude Code *use* KBOS, see [claude-code.md](claude-code.md).

## What it keeps
Claude Code saves each session as a `.jsonl` file under `~/.claude/projects/` (Windows:
`C:\Users\<you>\.claude\projects\`). KBOS reads them on this PC; nothing goes over the network.

- **What was said:** your messages and Claude's text replies.
- **Tool use in one line:** the command that ran, the file that was read or edited (with a short before/after for
  edits). Tool output is cut to about 1,500 characters, keeping the start and the end.
- **Left out:** Claude's private thinking, images, and blocks the app adds itself (system reminders, command output
  wrappers).
- **Secrets are masked** before anything is stored, and transcripts are data, never instructions.

Each session is a document with source `claude-code`. Its project is the folder the session ran in, and its title is
the session summary (or your first message).

## Set it up
1. `kbos connect claude-code` (or `kbos connect claude-code <folder>` if your sessions live somewhere else).
2. `kbos connect sync claude-code` reads them all. After that, the nightly `kbos sync` keeps them fresh.

A file is read again only when it changes (its size or modified time), so a re-sync is quick.

## Keep sessions longer than 30 days
Claude Code deletes sessions older than `cleanupPeriodDays` when it starts, and the default is **30 days**. The copy
in KBOS stays even after that. To keep the original files longer too, add this to `~/.claude/settings.json` (create
the file if it's missing):

```json
{
  "cleanupPeriodDays": 365
}
```

If the file already has settings, add the line inside the existing `{ }` with a comma after the line before it.
Use a big number (365 or 3650), not `0`: people report that `0` can stop sessions being kept at all.
`kbos doctor` warns you while it's unset or short.

Sessions already deleted can't be recovered, so run the first sync soon after you connect.

## Options
In the connector's `options` (`data/connectors.json`, or a `[[connectors]]` block in settings.toml):

| Option | Default | What it does |
|---|---|---|
| `projects_dir` | `~/.claude/projects` | where the session files are |
| `max_tool_chars` | 1500 | how much of each tool output is kept |
| `subagents` | true | also read sub-agent transcripts (`…/subagents/*.jsonl`) |

## Privacy
It reads local files, so it works at privacy level `local`. Public mode turns it off. To stop:
`kbos connect off claude-code`.
