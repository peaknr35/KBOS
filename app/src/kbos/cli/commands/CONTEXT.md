# cli/commands/ — the `kbos` subcommands, one module per area

## Purpose
The body of every `kbos <command>`: a few lines each, calling a service. Split out of `cli/main.py` on 2026-11-11
(moves only). `cli/main.py` still builds the parser (`build_parser`), runs `main()`, and re-exports every name here, so
`kbos.cli.main:main` and `from kbos.cli.main import cmd_serve` keep working.

## File map
| File | Commands |
|---|---|
| `setup.py` | install, acceptance, doctor, trustbench, bench, tokens, serve, up, worker, ingest, sync |
| `knowledge.py` | projects, ask, feedback, lab, episodes, graphify, graph, wiki, claims |
| `memory.py` | context, observer, standing, receipts, capsule, decide, release, import-memory, handoff, plugins, embed, sleep, trust, remember, recall, troubleshoot, timer, answers, memory, forget, correct, index-dates, today |
| `world.py` | M73: contacts, owed, who, workspace, work-on, inbox, summary, meeting, email |
| `work.py` | brainstorm, spec, secure, debt, design, dispatch, agents, council, monitor, runs, team, update, answer, revise, loop, lesson, contextlab, vocab, unknown, skill, reflect, work, blueprint, goal |
| `connect.py` | remote, notify, nudges, listen, voice, failures, review, pitch, log, connect (every harness), notebook, computer; `_set_setting` (settings edits, also used by the API) |
| `admin.py` | grant, privacy, launch, phone, grade, board, task, people, cancel, retry, eval, architecture, models, maintenance, cache, backup, store, mcp, google-auth |

## Work here (the contract)
- **Load:** this file, then the one module that holds the command (table above), and `main.py`'s `build_parser` only to
  find or add its `add_parser("<name>")` line.
- **Skip:** the other five modules; the services the command calls, unless the change is in them.
- **Process:**
    1. Put new logic in the service, not here; a command stays a few lines.
    2. New command: add `def cmd_<name>(a)` to the area module, add its parser and `set_defaults(fn=cmd_<name>)` in
       `main.py`, and add its name to that module's re-import list at the top of `main.py`.
    3. Use `_svc()` from the module (it looks up `main._svc` at call time, so tests can swap it). Relative imports here
       go one level up: `from ...services import Services`, `from ..doctor import …`.
    4. Run Verify.
- **Outputs:** one command function, its parser line, and a test.
- **Human check:** the owner runs `kbos <command> --help` and the command once, and reads what it says changed.
- **System role:** no stock. The entry point for every terminal action, so a command that writes must say what it did.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/integration/test_cli.py quality/tests/unit/repo/test_docs_commands.py` ·
`python -m kbos --help` lists 98 commands.
