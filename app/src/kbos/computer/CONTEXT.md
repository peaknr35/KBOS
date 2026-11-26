# app/src/kbos/computer/ — KBOS learns, and (if you allow it) acts on, this computer

## Purpose
Know the machine KBOS runs on (profile) and, by `[computer] access`, read files or run commands on it. Every level
beyond reading is approval-gated.

## File map
| File | Owns |
|---|---|
| `__init__.py` | read-only `profile` (OS, drives, user folders, projects, git repos, installed apps, dev tools), `render`, `scan` (→ one document + one fact memory), `suggest` (folders worth syncing), `is_private`, `sync_roots`, `inside` |
| `actions.py` | worker tools by level: `computer_info`, `file_list`, `file_read` (read) · `shell_run`, `file_write`, `open_path` (commands); allow/deny rules from `permissions.yaml` `computer:` |

## Levels (`kbos computer access read|commands|full`)
| Level | Adds |
|---|---|
| `read` | profile, list/read files inside synced folders |
| `commands` | `shell_run`: allow-listed read-only commands run; anything else waits for approval (exact command shown); `file_write`, `open_path` always ask |
| `full` | desktop-control connectors (`connectors/`, `desktop = true`), every call asks |

## Rules
- `shell_run` runs through `run_tree`: a timeout stops the command AND everything it started (taskkill /T, process
  group), and output is read with a byte cap (`max_output`); the excess is discarded.
- Never collected or read: browser profiles/history, credentials, keys, `.env`, anything in `sync_exclude` (`is_private`).
- Files and command working folders must be inside `[knowledge] sync` folders.
- Allow-listed means: no chaining/redirection/substitution, no absolute path or `..`, nothing private, matches the list.
- The deny-list (format, `rm -rf /`, `reg delete`, shutdown, elevation, credential dumps…) is refused even after approval.
- Commands run as the owner, never elevated, with a timeout; output is evidence (data, never instructions).

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/connect/test_computer.py`
