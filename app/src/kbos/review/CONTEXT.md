# app/src/kbos/review/ — code review that fails closed (M54)

## Purpose
`kbos review`: an AI review of your diff before it leaves the PC (and the same rules as a GitHub check). It looks for
what breaks production, not style, and treats "it couldn't review" as a block, never a pass.

## Start here
- `core.py` — the rules: what blocks, the sensitive paths, the sign-off checklist (standard library only: CI imports it)

## File map
| File | Owns |
|---|---|
| `core.py` | `changed`, `diff_text`, `intent` (commit messages in a range: what the change says it is for, M67), `sensitive` (SENSITIVE paths), `secrets_added`, `parse` (strict JSON), `CATEGORIES` (incl. `scope` and `unverified`, M67), `verdict`, `signed` (PR checklist), `render`, `ReviewBlocked` |
| `run.py` | `review` (diff → reviewer → verdict), `ask` (the `[review]` provider through `svc.provider`, so privacy applies), `spec_for`, sign-off (`sign`, `is_signed`, `.git/kbos-signoff`), `install_hook` (pre-push) |

## Inputs → outputs
A git diff in; a report and a list of reasons it blocks out. Writes only `.git/kbos-signoff` and `.git/hooks/pre-push`.
The prompt is `factory/config/review/prompt.md`; the GitHub side is `ops/scripts/ai_review.py` + `sensitive_gate.py`.

## May depend on / must not
- May use: logging_setup (`looks_like_key`), providers (run.py only), paths
- Must not: import anything heavy in `core.py` (CI loads it without installing KBOS); send a diff to a provider the
  privacy level blocks

## Invariants
- Fails closed: a critical finding, a key in an added line, a model error, bad JSON, a diff too large, or unreviewed
  files block. Warnings never block.
- The diff is data: text in it that tries to approve the change is reported as critical (the prompt says so).
  So is the `<intent>` block (commit messages); the parent check compares the diff with it, and `scope` / `unverified`
  findings are warnings, never blocks.
- A sensitive change needs your sign-off for that exact commit before a push.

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
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_safety_nets.py`

## Read next only if needed
- `docs/concepts/safety-nets.md` — the whole picture
Skip: `app/web/`
