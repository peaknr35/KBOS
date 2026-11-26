# factory/kits/ — ICM tools that ship with KBOS

Five tools for building and checking ICM workspaces (numbered stage folders, a `CONTEXT.md` per folder, a person
reviewing at each handoff). They ship in the KBOS Claude Code plugin (`app/packages/claude-plugin/`, built by
`ops/scripts/build_claude_plugin.py`). Any other AI tool can open the folders directly.

| Folder | Kind | What it does |
|---|---|---|
| `icm-architect/` | skill | Interviews you one question at a time, then builds an ICM workspace; also audits and restructures an existing folder. By Jake Van Clief, MIT (its `LICENSE` stays with it). |
| `website-icm-architect/` | skill | From a client transcript: looks up the client's site, reviews and social pages, asks 2–5 follow-ups, builds a website workspace; can run many clients privately under one agency folder. |
| `repo-rebirth/` | skill | Turns a repo into an ICM workspace or a rebuild plan (clean-room, never runs the original) and audits folders against ICM. Fill in `_config/config.json` (`author`) before use. |
| `discovery-to-scope/` | kit | Discovery-call notes → a process map → a proposed scope; you review after each stage. Start at its `START-HERE.md`. |
| `meeting-to-package/` | kit | Meeting notes → a package people can use: checklist, decisions, actions. Start at its `START-HERE.md`. |

The two kits start from notes or a finished transcript. They don't record or transcribe.

## Rules
- These are copies. Change them here, then rebuild the plugin. Each tool keeps its own `SKILL.md` / `CONTEXT.md` contract.
- Tracked files use stand-in names only. Personal settings (author, email) are blank placeholders you fill in locally.
- A kit's run outputs belong in a working copy of the kit (copy the folder out first), never in this folder.
- Not imported as knowledge and not linted or tested by KBOS's suite (`quality/tests` and `app/src` only). `repo-rebirth`
  keeps its own `tests/`.

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`discovery-to-scope/`, `icm-architect/`, `meeting-to-package/`, `repo-rebirth/`, `website-icm-architect/`), read that folder's guide next and stop reading here.
- **Skip:** `../config/`, `../contracts/`, `../playbooks/`, `../rubrics/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
