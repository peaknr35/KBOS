---
status: predictions written; waits for the code split (see 1b), then six tasks
predictions_written: 2026-11-11
started: 
---
# Hand test: does a pre-change brief make AI changes break less?

The gate for M71. Run by hand on KBOS's own repo, before anything is built. It can prove the idea wrong, which is the point.

## 1. Write your predictions first (before task 1)
Written by the owner on 2026-11-11, before any task:
```
I think briefed tasks will break: UNSURE (honestly don't know).
Because, my guess at the main causes today, ranked:
  1. It forgets what we decided (redoes settled things, ignores agreed rules)
  2. It doesn't know what else depends on a file (other files and tests)
  3. The code is hard to change (big tangled files: cli/main.py, mcp/__init__.py)
If I'm right, I expect: of the 3 unbriefed tasks, about 1 of 3 breaks something on a normal task,
  and 3 of 3 on a big one. I'd like it to be 0 of 3.
If I'm wrong, I might see: briefed tasks break as often as the others (then cause 3, the code, is the real one).
What I'll do after either result: fix the code first (split cli/main.py and mcp/__init__.py), then run this
  test, then build M71 or drop it as section 4 says.
```

## 1b. Order (the owner's choice)
1. Split `cli/main.py` and `mcp/__init__.py` first (moves only, no behaviour change; plan Part 2, step 4).
2. **Then** run the six tasks, all on the split code, so every task runs on the same code.
3. Then decide (section 4).

What each result points to, using the ranked causes:
- Briefed tasks break less, mainly where a **decision** was in the brief → cause 1 is real; M71 should lead with decisions.
- They break less where the brief named **dependent tests** → cause 2 is real; M71 should lead with `impact()`.
- They break about the same, even after the split → the tasks are too big; try smaller tasks before any build.

## 2. The six tasks
Take your next six real coding tasks, in the order they come. Alternate: odd = as today, even = briefed.
Don't pick tasks to make the brief look good.

**The brief (even tasks), assembled by hand before the agent edits anything:**
1. The `CONTEXT.md` of each folder the task will touch: its Invariants and its "Work here" block.
2. Any decision about those files: `kbos decisions` and `docs/decisions/` (search the file or folder name).
3. What the change touches: `graph_impact` (MCP) on the files, and the tests it names.
4. Paste it to the agent with: "Before you edit, tell me which of these the change touches. Run those tests after."

## 3. Record each task (right after it's done)
| # | Task (one line) | Size (small / big) | Briefed? | Tests that went red after the change | Things it touched that it shouldn't | Broke a decision? (which) | Times you re-explained | Tokens (if shown) | Minutes | Your verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | no | | | | | | | |
| 2 | | | yes | | | | | | | |
| 3 | | | no | | | | | | | |
| 4 | | | yes | | | | | | | |
| 5 | | | no | | | | | | | |
| 6 | | | yes | | | | | | | |

**Size matters** (you expect big tasks to break far more): compare small with small and big with big. If the briefed
tasks were all small and the others all big, the result says nothing. Write the size *before* the task starts.
"Big" = touches 3 or more files, or more than one folder.

"Tests that went red" = run `.venv/Scripts/python -m pytest -q` before and after; count tests that passed before and fail after.

## Before the six: the code split itself (a big task, not one of the six)
2026-11-11: `cli/main.py` (3,516 lines) split into `cli/commands/` (6 modules) by Claude, moves only.
- **Size:** big (8 files). **Briefed?** Partly: the agent mapped what imports `main.py` and which tests swap `_svc`
  before moving anything (a self-made brief).
- **What broke along the way, caught before finishing:** (1) every relative import in the moved code pointed one level
  too high, caught by lint; (2) the regex fix itself was broken by an escaping slip, caught by checking its output;
  (3) the new folder had no guide, caught by the structure test. And one unrelated catch: `docs/principles.md` named a
  command that doesn't exist (`kbos why`), caught by the docs test.
- **Tests red at the end:** 0 (1,027 pass; 125/125 strict evals).
- **Reading:** the big task did break things, 3 times, matching the owner's "3 of 3 on big tasks", but every break was
  caught by an existing check before it reached the owner. That points at checks running *during* the change, which is
  what the brief is meant to add. One data point, self-reported by the agent: grade P at most, not proof.

2026-11-11: `mcp/__init__.py` (991 lines) split into `mcp/tools/` (6 modules, 48 tools; 11 optional tools stayed) by
Claude, moves only, using the lessons from the cli split up front.
- **Size:** big (8 files). **Briefed?** Yes: the three earlier breaks were built into the script (one more dot on
  relative imports, a self-check on the tool count, a folder guide), and one new risk was predicted before testing.
- **What broke:** nothing reached the tests. The predicted risk (the SDK reads `Context` from module globals) was real:
  planted, it crashed the server with `NameError`, and `test_mcp_writer.py` caught it.
- **Tests red at the end:** see the full run; the live server answered with all 59 tools.
- **Reading:** same size of task, but with the earlier breaks turned into checks, 0 breaks vs 3. Two data points from
  the same agent, so grade P at most. It is the direction the brief predicts.
- **Process change:** `factory/playbooks/move-only-refactor.md`, so every break becomes a step for the next refactor.

## 4. Decide (write it here)
- **Build M71** only if briefed tasks broke clearly less (fewer red tests and fewer "touched what it shouldn't") and the
  brief didn't double the minutes.
- **Drop M71** if they broke about the same: the problem is task size or code shape, not missing context
  (thinking brief, alternatives F1 and F2).
- Six tasks is a small sample: the result is grade P for *this* owner only, not a general claim.

## Debrief
Prediction vs result, and what it taught. Copy the line to the business workspace judgment log
(`00_foundation/systems-map.md`).
