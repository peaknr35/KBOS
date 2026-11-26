# app/src/kbos/guard/ — rules every AI tool's actions pass before they run (M73 part 1)

## Purpose
Blocks three things before an AI tool does them: reading secrets, changing KBOS's own engine from a session working on
something else, and one company's folder reaching into another's. Hooks enforce; CLAUDE.md only informs.

## Start here
- `__init__.py` — the three rules and `decide()`; each rule is a plain function a test can remove

## File map
| File | Owns |
|---|---|
| `__init__.py` | `secret_read`, `engine_write`, `company_leak`, `RULES`, `decide(event, root, isolate)`; `canonical` (each tool's event → the same names); `outside_write`, `WARNINGS`, `warn` (asks first, Claude Code only) |
| `hook.py` | `python -m kbos guard --for-hook [--as codex\|cursor\|gemini]`: reads the tool call on stdin, prints a deny in that tool's shape, or nothing (Cursor: an explicit allow); `[guard]` settings, `KBOS_GUARD=off` |

## Inputs → outputs
A PreToolUse event (`tool_name`, `tool_input`, `cwd`) → a deny decision with the reason and how to get past it, or
silence (the AI tool's own permission rules then decide).

## May depend on / must not
- May use: the standard library, `paths` (only in `hook.py`).
- Must not import: `config` (the settings model is too slow for a hook on every tool call), storage, providers, anything with a model.

## Invariants
- Never says "allow" except to Cursor (which reads silence as invalid); otherwise "deny", "ask" (Claude Code, writes outside the folder) or nothing.
- Never crashes a tool call: any error means nothing is blocked.
- Every block says how to get past it on purpose.
- Installed only by `kbos connect claude-code --guard` (opt-in, shown before it's written); `refresh_hooks` never adds it,
  but keeps it current on its own (as it does the capture hooks), even when it's the only KBOS hook.
- Names are matched as Windows opens them: `.env.`, `.env ` and `.env::$DATA` are `.env` (M74 S1-2). In a session whose
  folder is a drive path, a Git Bash path `/e/x` is `E:/x`; a Glob's folder part (before its first wildcard) is checked (S1-3).
- Known limits: a path relative to a directory the shell changed to (`cd .. && cat harbor/x`) isn't seen, since the guard
  can't know the shell's directory after `cd`; a glob over the shared parent (`../**/*.md`) isn't a sibling's folder.

## Work here (the contract)
- **Load:** this file, then `__init__.py`.
- **Skip:** the rest of `app/src/kbos/`; `connectors/claude_code.py` unless the change is about install or removal.
- **Process:**
    1. Write the failing case in `quality/tests/unit/system/test_guard.py` (the call that should be blocked, or allowed).
    2. Change one rule, or add one to `RULES` with its own planted-removal test.
    3. Run Verify.
- **Outputs:** a rule change and its test; a new rule also gets a line in the M73 spec.
- **Human check:** the owner reads the block message and it says, in plain words, what was blocked and how to do it on purpose.
- **System role:** a balancing loop on the AI tools: it holds no stock, and stops the action before the leak happens instead of finding it after.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_guard.py`

## Read next only if needed
- `history/milestones/M73-personal-world/spec.md` — part 1, and what's still to come
Skip: `data/`, `references-private/`
