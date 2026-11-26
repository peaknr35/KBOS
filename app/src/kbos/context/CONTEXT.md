# context/ — what each model call is allowed to see

## Purpose
Compile a fresh, bounded context for one worker step and record it as a **manifest**. This is where ICM's
"load only what the step needs" becomes code: no worker ever inherits another worker's conversation.
Why: Every worker call gets a bounded, auditable context manifest instead of an ever-growing chat transcript (M3, ADR 0002).

## File map
| File | Owns |
|---|---|
| `compiler.py` | `compile_context(ctx, task_text, output_shape, memory_query, input_artifact_ids)` → `(system, user, manifest)` |
| `needles.py` | `extract(text)`: lines kept word for word (hex ids, paths, 4+ digit numbers, hard constraints beside one), M67 |
| `pack.py` | `fit(ctx, task, items, render)`: the evidence as-is, or a five-section pack (decode header, task, needles, gist, file index) once it would pass half the model's window; `window_for` reads `[models] context_windows`, then `[providers.x] context_window`, then 32k |

## What goes in (and nothing else)
persona instructions · the stage's `CONTEXT.md` · evidence rules (stages 02–04) · memory recalled with the
persona's `retrieval_profile` (`answer` broad / `act` narrow) · allowed tool list · the task's own input.

## Invariants
- Half the window is a ceiling, not a target: under it the worker sees the material whole, exactly as before M67.
  The manifest records `prompt_tokens` and `pack_applied`.
- Manifest fields match `factory/contracts/context-manifest.schema.json`; instruction files are hashed so a changed stage
  contract is visible across runs.
- Memory is wrapped as data. Public mode recalls nothing.

## Work here (the contract)
- **Load:** this file, then `compiler.py` (what a worker sees), `pack.py` (when evidence is too big) or `needles.py` (lines kept word for word).
- **Skip:** `memory/retrieval/` internals (it's called, not changed here); `factory/workflows/` stage text.
- **Process:**
    1. Reproduce in `test_runtime.py -k manifest`.
    2. Whatever goes in is listed in the manifest: nothing reaches a worker unrecorded.
    3. Half the model's window is a ceiling, not a target. Run Verify.
- **Outputs:** code plus a manifest test.
- **Human check:** The owner opens one run's manifest: it lists exactly what the worker saw, with token counts, and nothing from another worker's conversation.
- **System role:** The valve on the context stock (principle P4): it bounds what each model call loads and records it. The wasted-context number (sent minus cited) is measured downstream but never fed back here: an open loop.

## Verify
`pytest quality/tests/unit/test_runtime.py -k manifest`
