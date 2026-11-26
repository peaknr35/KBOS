# factory/config/teams — team templates (saved swarms)

Each `*.yaml` is a team you launch by name: `kbos team run <key> --var topic=…`, the Agents screen's Teams section,
or MCP `team_run`. Read by `app/src/kbos/runtime/teams.py`. Your own teams live in `data/teams/` (private; same key
overrides the one here) — `kbos team new <key> --from <key>` copies one there to edit.

| File | Team |
|---|---|
| `seo-team.yaml` | Keywords, three post drafts, technical SEO, link ideas, a 90-day calendar |
| `content-repurpose.yaml` | One note → social posts, a video script, a newsletter blurb |
| `weekly-report.yaml` | Your week from your own notes and decisions (good on a schedule) |
| `business-blueprint.yaml` | One business process → interview, problem + workflows, two designs, a critic, decisions and three vertical slices on the board; then `kbos blueprint import <run-id>` (M36) |

**Fields:** `key`, `name`, `description`, `mission` (with `{vars}`), `vars` (`name: help`; help starting "optional"
= not required), `budget_tokens`, `max_workers` (≤ `[teams] max_workers`), `done_when`, `constraints`, `review.model`,
`seats[]` (`label`, `role` researcher|coder|analyst, `specialist` @slug, `model` cheap|default|provider/model,
`after`, `brief`, `outputs` file names or globs the seat must write with `write_output`, `tools` the seat's grants:
only ever a subset of its role's `allowed_tools`), `station.rooms` (room positions saved by the Station view).

**Rules:** a seat that doesn't write its files is sent back once; still missing → the run asks you instead of
passing. Schedules are only yours (`kbos team schedule`, `data/teams/schedules.json`); nothing here fires by itself.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../agents/`, `../council/`, `../policies/`, `../review/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
