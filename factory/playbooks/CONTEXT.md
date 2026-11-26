# playbooks/ — procedures for coding agents (and you)

Each playbook is a short, numbered procedure. Read only the one your task needs.

| Playbook | Use when |
|---|---|
| `icm-architect.md` | Restructuring folders, adding a subsystem, or auditing the ICM layout. Also run by `/icm-architect`. |
| `client-audit.md` | Before setting KBOS up for a client: the eight-part discovery audit, where each answer lands, the read-back, and the 30/90-day re-audit |
| `implement-feature.md` | Building anything from a milestone spec |
| `move-only-refactor.md` | Splitting a big file without changing behaviour: map, move by script, check in order, plant a predicted risk; every past break is a step |
| `next-yes.md` | Turning the owner's proof folder (`data/next-yes/`) into a pitch, offer or proposal for one person; `kbos pitch` drafts it (M55) |
| `ship-gate.md` | Before handing back or shipping anything: seven habits while working, the eight-question gate before (M67) |
| `recover-run.md` | A research run is stuck, failed, or a worker died |
| `support-triage.md` | Someone can't log in, KBOS won't start, an import failed, the database is locked, data looks gone, or spend surprised them |

Rule: playbooks *propose before they move*. Nothing gets moved or deleted without the owner's approval.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../config/`, `../contracts/`, `../kits/`, `../rubrics/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
