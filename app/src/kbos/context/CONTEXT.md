# context/ — what each model call is allowed to see

## Purpose
Compile a fresh, bounded context for one worker step and record it as a **manifest**. This is where ICM's
"load only what the step needs" becomes code: no worker ever inherits another worker's conversation.

## File map
| File | Owns |
|---|---|
| `compiler.py` | `compile_context(ctx, task_text, output_shape, memory_query, input_artifact_ids)` → `(system, user, manifest)` |

## What goes in (and nothing else)
persona instructions · the stage's `CONTEXT.md` · evidence rules (stages 02–04) · memory recalled with the
persona's `retrieval_profile` (`answer` broad / `act` narrow) · allowed tool list · the task's own input.

## Invariants
- Manifest fields match `factory/contracts/context-manifest.schema.json`; instruction files are hashed so a changed stage
  contract is visible across runs.
- Memory is wrapped as data. Public mode recalls nothing.

## Verify
`pytest quality/tests/unit/test_runtime.py -k manifest`
