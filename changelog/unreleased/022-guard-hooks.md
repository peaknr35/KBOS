## Unreleased — a guard that stops AI tools before they leak

Turn it on with `kbos connect claude-code --guard`. It shows you the hook, asks, then adds it to Claude Code. From then
on, Claude Code is blocked from three things, and each block says why and how to do it on purpose:

- reading secrets: `.env`, keys, token files, KBOS's secret folders (directly or through a shell command)
- changing KBOS's own engine from a session working on another project
- reaching from one company's folder into another's: list the folder that holds your companies under `[guard] isolate`
  in `settings.toml`, and each company inside it is kept apart

Off for one session: start the tool with `KBOS_GUARD=off`. Remove it: `kbos connect claude-code --guard --remove`.
Other AI tools get the same rules next. Details: `history/milestones/M73-personal-world/spec.md`.
