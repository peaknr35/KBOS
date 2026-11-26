# quality/evals/cases/system/ — eval cases for security, troubleshooting, voice, speaking up, brains and the Context Lab

| Case | Fails if |
|---|---|
| `contextlab-answer-key-never-sent.yaml` | a Context Lab answer key reaches a model request, or a trial goes unrecorded |
| `contextlab-over-budget-infeasible.yaml` | an over-budget request is cut or sent instead of marked infeasible |
| `contextlab-invented-quote-fails.yaml` | a right value with an invented quote passes the Context Lab grader |
| `brains-events-in-their-brain.yaml` | an event isn't counted by its folder's brain and those above it, or a sibling hears it |
| `secure-finds-planted-problems.yaml` | the audit misses a planted key / shell=True / SQL from a value, shows the key, or the probe would leave this computer |
| `brains-root-unchanged.yaml` | the whole brain's documents aren't the sum of its project brains |
| `brains-thinking-off-and-local.yaml` | background thinking is on by default, or would run on a cloud model |
| `launch-check-finds-gaps.yaml` | (see the case's `description`) |
| `nudge-promise-due.yaml` | (see the case's `description`) |
| `troubleshoot-contradiction.yaml` | (see the case's `description`) |
| `troubleshoot-correct-stop.yaml` | (see the case's `description`) |
| `troubleshoot-hand-off.yaml` | (see the case's `description`) |
| `troubleshoot-names-the-cause.yaml` | (see the case's `description`) |
| `voice-correction-mid-task.yaml` | (see the case's `description`) |
| `voice-no-false-done.yaml` | (see the case's `description`) |
| `voice-stop-is-not-cancel.yaml` | (see the case's `description`) |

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
