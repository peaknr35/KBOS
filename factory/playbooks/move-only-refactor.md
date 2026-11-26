# Playbook — move-only refactor (split a big file without changing what it does)

Built from real moves (2026-11-11: `cli/main.py` 3,516 → 724 lines; `mcp/__init__.py` 991 → 375; 131 unit tests and
125 eval cases regrouped into subfolders). Each step below
exists because skipping it broke something once. That is the loop this playbook closes: **a break becomes a check**, so
the next refactor doesn't repeat it. Add a row to "Breaks so far" whenever a new one happens.

## 1. Map before you move (read only)
1. Every importer of the file: `grep -rn "from .*<module> import\|<module>\." app ops quality pyproject.toml`.
2. Every test that swaps something inside it: `grep -rn "monkeypatch.setattr(<alias>" quality`. Those names must stay
   looked-up at call time (e.g. `_svc()` in each new module calls `main._svc()`).
3. The seams: section comments or function starts, so each new module is one contiguous block, moved in order.
4. What can only be found by reading: anything a library resolves from module globals (type hints such as
   `Context`), decorators with side effects, module-level state.
5. Moving *files* into subfolders: every `Path(__file__).parents[N]` needs N+1; helpers found by `with_name` must move
   with their user; imports between moved files need the new package path; and every loader that globs the folder
   (`glob("*.yaml")`) must look in subfolders (`rglob`).

## 2. Move with a script, never by hand
- Copy blocks byte for byte; compute each module's imports from the code (AST), don't guess them.
- **Relative imports get one more dot** when code moves one folder deeper (`from ..x` → `from ...x`).
- Re-export every moved name from the old module, so outside callers and the entry point don't change.
- The script checks itself and refuses to write on a mismatch (e.g. count of `@tool(` before = after).
- Keep a copy of the original file in your temp folder until every check below is green.

## 3. Check, in this order
1. `ruff check app/src` (catches wrong imports and names).
2. The importers from step 1 still resolve: `python -c "from <module> import <each name>"`.
3. The subsystem's own tests, then the full suite: `.venv/Scripts/python -m pytest -q`.
4. Strict evals: `kbos eval run --provider stub --strict`.
5. The real thing, live: the command, the server, the tool, started the way a user starts it.
6. `python ops/scripts/check_icm.py`: the new folder has its `CONTEXT.md` with the work contract.
7. **Plant one predicted risk** and see a test go red, then restore. A risk no test catches gets a test.

## 4. Record
A line in `history/milestones/M71-change-guard/hand-test.md` ("before the six") and the judgment log: size, what broke,
what caught it, red at the end.

## Breaks so far (each one is now a step above)
| Date | Refactor | What broke | Caught by | Now step |
|---|---|---|---|---|
| 2026-11-11 | cli split | relative imports pointed one level too high | ruff | 2 (one more dot) |
| 2026-11-11 | cli split | the fix's regex lost `\b` to an escaping slip | checking the script's output on samples | 2 (script checks itself) |
| 2026-11-11 | cli split | new folder had no guide | ICM structure test | 3.6 |
| 2026-11-11 | (docs) | `principles.md` named a command that doesn't exist | docs-command test | 3.3 |
| 2026-11-11 | tests/evals regroup | nothing broke: the map (step 1.5) found the 4 traps first; the planted `glob` loader found 0 cases and a test went red | step 1.5, 3.7 | 1.5 |
| 2026-11-11 | mcp split | `Context` imported inside `register()`: the SDK resolves tool hints from module globals → `NameError` | predicted in step 1.4, planted, caught by `test_mcp_writer.py` | 1.4, 3.7 |

## Never
- Change behaviour in the same batch as a move.
- Hand-edit a moved block "while you're there".
- Call it done before the live check (3.5).
