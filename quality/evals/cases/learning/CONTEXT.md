# quality/evals/cases/learning/ — eval cases for learning from outcomes: lessons, loops, promotion

| Case | Fails if |
|---|---|
| `loop-passes-after-rounds.yaml` | the loop doesn't send the judge's notes back until it passes, or loses a round's score |
| `loop-judge-not-builder.yaml` | the same model is allowed as builder and judge |
| `lesson-reaches-the-prompt.yaml` | an active writer lesson is missing from the writer's instructions, or a coder's lesson leaks in |
| `proposed-lesson-not-used.yaml` | a lesson KBOS proposed is used before the owner approved it |
| `lesson-needs-evidence-and-test.yaml` | a proposed lesson is approved with no supporting episode, or a backed one can't be approved or never reaches the prompt |
| `learning-failed-work-not-captured.yaml` | (see the case's `description`) |
| `learning-finished-work-captured.yaml` | (see the case's `description`) |
| `learning-owner-model-approved-only.yaml` | (see the case's `description`) |
| `learning-owner-model-needs-evidence.yaml` | (see the case's `description`) |
| `learning-past-work-recalled.yaml` | (see the case's `description`) |
| `learning-skill-split-run-not-a-pattern.yaml` | (see the case's `description`) |
| `learning-skill-three-independent.yaml` | (see the case's `description`) |
| `learning-skill-two-passes-not-enough.yaml` | (see the case's `description`) |
| `learning-skill-unapproved-not-used.yaml` | (see the case's `description`) |
| `repeat-mistake-becomes-rule.yaml` | (see the case's `description`) |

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
