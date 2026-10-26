# .claude/ — Claude Code project config

- `commands/icm-architect.md` — `/icm-architect`: runs `factory/playbooks/icm-architect.md` (inspect → propose → approve → migrate).
- `agents/jev.md` — `jev` subagent: designs/reviews TypeSafe Jev questions + thresholds (`app/src/kbos/judge/`).
- `launch.example.json` — dev preview config: an offline demo server (stub model, separate `data/demo/`) on :8790.
  Copy it to `launch.json` (yours, machine-specific, not published) to use it with Claude Code's preview.
