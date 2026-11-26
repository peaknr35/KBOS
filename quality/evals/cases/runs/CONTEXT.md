# quality/evals/cases/runs/ — eval cases for research runs, teams, the council, the board, specs and code gates

| Case | Fails if |
|---|---|
| `recovery-dead-worker.yaml` | a run doesn't recover from a killed worker |
| `research-end-to-end.yaml` | goal → 4 stages → report with resolving citations, within budget |
| `team-seat-model.yaml` | a team seat doesn't run on its template's model and specialist, or the router line doesn't say so |
| `team-outputs-required.yaml` | a seat that never writes its file passes anyway instead of being sent back and then held for you |
| `unknown-no-decision-waits.yaml` | a research question that affects no decision enters the open queue |
| `unknown-answer-settles-decision.yaml` | answering leaves the decision open, drops the finding as evidence, or loses the next step |
| `unknown-overdue-on-today.yaml` | a research question past its time limit doesn't show on Today |
| `team-business-blueprint.yaml` | the shipped business-blueprint team doesn't finish with all eight blueprint files |
| `codecheck-error-fed-back.yaml` | a worker's code that doesn't build is accepted without the error going back, or without a flag |
| `codecheck-clean-passes.yaml` | correct code is flagged, or broken code (syntax, undefined name, bad JSON) isn't |
| `spec-task-graph.yaml` | an idea doesn't become four stage files and an acyclic, scored task list, or cards don't wait for their dependencies |
| `council-ruin-cap.yaml` | one seat at likely ruin doesn't cap the verdict at RESHAPE |
| `council-unanimity-crux.yaml` | a unanimous round 1 isn't challenged with the strongest unargued option |
| `council-quote-verified.yaml` | a lens's made-up quote survives |
| `station-grant-within-role.yaml` | a Station room can be given a tool its role doesn't have |
| `station-hallways-no-circle.yaml` | a valid Station save isn't stored as your copy with its hallway and grant |
| `code-mode-finds-by-need.yaml` | a connector catalog is pasted into the prompt, or find_tools doesn't return the tool the task needs |
| `council-decision-record.yaml` | a quick council doesn't seat exactly the named seats, score its math, or leave a decision record |
| `board-bounce-vague-task.yaml` | (see the case's `description`) |

## Work here (the contract)
- **Load:** this file, then the one case you need (open it by name; never read them all).
- **Skip:** the other case groups (`../`).
- **Process:**
    1. Copy the nearest case here as a starting point; one behaviour per case, with its `area`.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file here, and its row in the table above.
- **Human check:** The owner reads the case's `description`: what must and must not happen, in their words.
- **System role:** each case is one promise the eval loop keeps (`app/src/kbos/evals/CONTEXT.md`). The runner finds cases in every subfolder.
