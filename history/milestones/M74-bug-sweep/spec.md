---
id: M74
title: Bug sweep — 24 reproduced bugs fixed, each behind a test that failed first
status: built and merged (2026-11-13)
updated: 2026-11-13
---
# M74 — Bug sweep (contract v1, five-agent build, upgrade mode)

## What will be built
Fixes for the 24 bugs three read-only scouts reproduced on scratch data on 2026-11-13, each with a regression test
that fails on today's code and passes after the fix. Nothing else: no new features, no refactors beyond the fix.

Baseline (before any change): 1176 tests pass, 3 skipped; `ruff check app/src` clean; dashboard builds; strict stub
evals 126/126; `check_icm.py` clean.

## Acceptance criteria (every one checked by QA)
| # | Criterion | How it is verified |
|---|---|---|
| AC1 | Each bug below has a test named in its builder's test file that fails on the baseline commit and passes after | QA runs each new test against the baseline (`git stash`/worktree) and after |
| AC2 | The full suite still passes; no test is deleted or weakened | `pytest -q` count ≥ 1176 + new tests, 0 failed; diff review of existing tests |
| AC3 | `ruff check app/src`, `check_icm.py`, the secret scan and strict stub evals stay clean | the commands, actual output |
| AC4 | Each builder touched only its owned paths | `git diff --name-only` per branch against the ownership table |
| AC5 | Fixes match the behaviour in the "Fix" column and the interpretation register | QA reads each diff against this spec |

## Ownership (one owner per path; everything else is read-only)
| Builder | Owns | Test file it creates |
|---|---|---|
| A guard | `app/src/kbos/guard/`, `app/src/kbos/connectors/claude_code.py` | `quality/tests/unit/system/test_m74_guard.py` |
| B world | `app/src/kbos/world/`, `app/src/kbos/inbox/`, `app/src/kbos/memory/reports/owner_summary.py` | `quality/tests/unit/memory/test_m74_world.py` |
| C memory | `app/src/kbos/memory/semantic/store.py`, `memory/retrieval/recall.py`, `memory/metamemory/admission.py`, `app/src/kbos/knowledge/__init__.py`, `knowledge/evidence.py`, `app/src/kbos/storage/db.py` | `quality/tests/unit/memory/test_m74_memory.py` |
| D surfaces | `app/src/kbos/api/` (`ratelimit.py`, `auth.py`, memory routes), `app/src/kbos/mcp/__init__.py`, `mcp/tools/runs.py`, `mcp/tools/memory.py`, `app/src/kbos/cli/main.py`, `cli/commands/{memory,work,admin,knowledge,setup}.py`, `memory/semantic/decisions.py`, `memory/semantic/unknowns.py` | `quality/tests/unit/connect/test_m74_surfaces.py` |
Each builder also updates the CONTEXT.md of a folder it owns if an invariant changes. Shared files nobody edits:
`cli/commands/world.py`, `connectors/harness.py`, migrations, other tests.

## The bugs
### A — guard and hooks
| id | Defect (reproduced) | Fix |
|---|---|---|
| S1-2 | `.env.`, `.env ` and `.env::$DATA` pass `secret_read` and open the real file on Windows; shell `cat .env*`, `cat <.env`, `cat .e?v`, `Get-Content .env,README.md` pass | normalise names (strip trailing dots/spaces and `:stream`); shell pattern also catches `<`, `,`, `(` before and `*`, `?`, `,` after |
| S1-3 | Git Bash paths (`cat /e/clients/harbor/x`) and `Glob` patterns with wildcards (`../harbor/**/*.md`) pass `company_leak` | map `/x/...` to `X:/...`; check a Glob pattern's directory part |
| S1-4 | `refresh_hooks` never refreshes the guard when it is the only KBOS hook, nor the capture hooks: a stale Python switches them off silently | refresh guard and capture independently of the session hooks |

### B — world, inbox, summary
| id | Defect | Fix |
|---|---|---|
| S1-1 | after a hand edit, `rewrite_if_due` writes a new held file every sleep tick, forever | record the day in state when holding: one held file per day |
| S1-5 | Claude Code compact summaries (`isCompactSummary`) and bash-mode rows are saved as the user's words | skip `isCompactSummary` rows; drop `bash-input/stdout/stderr` blocks |
| S1-7 | with `core.hooksPath` set, the secret-scan hook goes where git never runs it, yet reports "added" | install into the configured hooks path, or report "not active: core.hooksPath is X" |
| S1-8 | a `#` in a company folder name breaks the roll-up's read-only URI and creates an empty file | percent-encode the path in the URI |
| S1-9 | "let me know…" and "I will not…" become actions; "Agenda:" becomes a person | skip `let me know` and negated commitments; ignore common label words |
| S1-10 | `kbos email label sam` / `@example` are accepted and can never match | require a full address or `@domain.tld` |

### C — memory, knowledge, storage
| id | Defect | Fix |
|---|---|---|
| S2-1 | `correct()` skips the secret, empty and injection checks and revives forgotten memories | run the same admission checks as `remember`; refuse a forgotten or rejected memory |
| S1-6 | saved-session messages (source `session`) become active memories, not proposals | source `session` always proposes |
| S2-2 | accented or non-Latin words (Zürich, Peña) never match in recall or evidence | Unicode word pattern (`\w+`) in the matchers |
| S2-3 | a `#` or `%` in the data path makes `open_file` open the wrong (empty, writable) file and back that up | build the URI from a percent-encoded path |
| S2-4 | changing only a document's title or front matter counts as "unchanged" | include title and metadata in the change hash |
| S2-5 | `resolve_conflict` revives forgotten memories and supersedes unrelated ones | require keep ≠ drop, both live, at least one in conflict; re-index the kept one |
| S2-6 | "my pw is…", "my passphrase is…", "mot de passe est…" are stored | add those words to the secret pattern |
| S2-7 | a lone UTF-16 surrogate crashes remember / ingest (HTTP 500) | replace unpaired surrogates on the way in |

### D — API, MCP, CLI
| id | Defect | Fix |
|---|---|---|
| S3-1 | MCP `lesson_add` makes an active rule for every agent, recorded as the owner's | AI-added lessons are `proposed`, source `mcp:<client>`; the owner approves |
| S3-2 | MCP `decide` records an AI's decision as the user's | record `decided_by = mcp:<client>` |
| S3-3 | MCP `decide` requires `title` even for recording an outcome | `title` defaults to empty; required only for a new decision |
| S3-4 | a bad `review` value crashes MCP `decide` and `kbos decide` | a clear error message |
| S3-5 | a non-ASCII bearer token gives HTTP 500 on every route | compare tokens as bytes |
| S3-6 | 13 CLI commands print a traceback for a missing id or file | a one-line `kbos: <reason>` and exit 1 |
| S3-7 | approve / resolve / forget / cancel / claims approve (CLI) and memory approve, pin, close, delete, resolve, trust (API) report success for ids that don't exist | check the id exists: exit 1 / HTTP 404 |
| S3-8 | MCP `unknown_add` creates a decision before rejecting a bad `due` | validate before writing |

## Interpretation register (choices made; change any before approving)
1. S2-6: SSNs and card numbers are **not** added as secrets in this sweep (policy call, left to the owner).
2. S3-1: lessons an AI tool adds wait for the owner (`kbos lesson approve`); lessons the owner adds stay active at once.
3. S3-2: AI-recorded decisions keep their status but name the tool, so `kbos memory why`-style history shows who.
4. S1-3: `cd .. && cat sibling/x` (a path relative to a changed directory) stays out of scope: the guard can't know
   the shell's directory after `cd`. Recorded as a known limit in the guard's CONTEXT.md.
5. Unconfirmed suspicions from the scouts (time zones in `valid_until`, cache keys, `engine_write` via shell, `~` in
   settings paths, Gemini `absolute_path`, board `author="you"`) are **out of scope**: listed for a later sweep.

## Human-only operations
Merging the builders' branches into this branch, and any commit, happen only after QA and on the owner's word.
Nothing is pushed, deployed or sent.

## Approval
Owner: approved as written, 2026-11-13 ("Approve, start builders").

## Result (fresh QA, then merged on the owner's word: "Approve and merge")
- AC1 pass: the 124 new tests: 91 fail on `bbf33a7`, all pass after; each of the 24 bugs has a test that failed first.
- AC2 pass: 1300 passed, 3 skipped, 0 failed, run twice; no existing test changed or deleted.
- AC3 pass: ruff, `check_icm.py`, secret scan, command manual, strict stub evals 126/126.
- AC4 pass with one owner-approved deviation: Builder D changed `memory/procedural/lessons.py` (one line: `mcp:`
  lessons skip the evidence gate because the owner's approval is their gate; without it S3-1 couldn't be approved).
- AC5 pass: CLI, API and MCP journeys on scratch data across all four builders' changes.
- Known side effect: the guard also blocks wildcard dot-file commands (`ls .*`, `cp -r .* x`); everyday commands pass.
- Not run: the dashboard build (no web files changed) and a live global `core.hooksPath` (unit-tested only).

## Follow-ups found by QA (outside this contract)
1. Inbox double claim on Windows: `os.rename` in `inbox/process.py` `claim()` isn't exclusive; two runs can process
   one saved session (49/300 in a thread race; present before M74). Fix: an exclusive lock file per claim.
2. `correct()` on an already superseded memory succeeds, leaving two active memories.
3. An API `correct` from a non-owner app is checked but goes in active; `remember` from the same app is proposed.
4. The CLI now turns every ValueError / LookupError / FileNotFoundError into one line (`KBOS_DEBUG=1` shows the
   traceback): broader than asked.
5. Small: `memory/CONTEXT.md` doesn't mention the `mcp:` lesson exemption; a stray line join in `inbox/save.py`;
   "my pw is…" refused with the reason "asks to reveal a secret".
