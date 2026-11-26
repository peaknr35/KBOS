## Unreleased — who, saved sessions, the daily summary, meetings, email drafts and workspaces

- **`kbos who "Sam"`** shows one person: their org, what's owed both ways, meetings, last contact and your
  memories about them with sources. AI tools get the same through MCP `who` and `owed`.
- **Save now, process later:** `kbos connect claude-code --capture` saves your messages when a session ends;
  `kbos inbox process` (or the next idle moment) turns them into proposals for `kbos memory review`.
- **`kbos summary`**: a short summary of your focus, open threads and what's owed soon, rewritten once a day.
  Lines that stop being true move to the daily log; if you edit it yourself, KBOS never writes over you.
- **`kbos meeting import call.vtt --me "Your Name"`** proposes the meeting, its people and the promises made.
- **`kbos email triage`** sorts synced Gmail; teach it with `kbos email label @promo.example ignore`;
  `kbos email draft <id> --say "..."` writes a draft file. KBOS never sends.
- **`kbos workspace add site E:\\site`** registers a project folder with a secret scan before each commit;
  `kbos work-on site` shows where it is and what's open there.

Details: [M73](../../history/milestones/M73-personal-world/spec.md).
