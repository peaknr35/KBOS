# Verify Cases — Building Test Inputs from a Spec

Stage 08 reference. How to turn behavior contracts into runnable diffs.

## Principle
Every interface in SPEC.md is a contract. Verify builds inputs that
exercise each contract. If Docker comparison is off, the spec itself is
the ground truth.

## Input generation per interface

### Happy path
One obviously-valid input matching the documented shape. Expected output:
whatever SPEC.md says.

### Boundaries
- Empty input (string/list/zero)
- Max size (spec's upper bound)
- Single element (for collections)

### Documented errors
Spec says "returns error when X" → build input triggering X. Expected
output: documented error in documented form.

### Undocumented (optional)
Fuzz-style inputs. Record outputs without labeling — they inform the user
what the spec missed.

## Running inputs

### Rebuild side
Direct execution in user's environment.

### Original side (opt-in)
Never improvise a Docker command. Generate it:

    python scripts/verify_diff.py --emit-docker --image <img> --inputs <in> --outputs <out> --cmd "<entrypoint>"

It adds `--network none`, `--read-only`, `--cap-drop ALL`, `no-new-privileges`,
non-root user, PID/memory/CPU limits, and a read-only input mount. Running the
original requires unsealing the source (`ledger.py unseal --reason ...`), which
is logged. Do it only AFTER `rebuild-end`, or the clean-room window breaks.

## Case naming
Name files `<feature-slug>__<case>.<ext>` (e.g. `add-note__empty-title.json`)
so `parity_score.py` can credit the right SPEC feature.

## Diff rules
- Byte-identical → match
- Semantically equivalent (whitespace, JSON key order) → match with note
- Different values → mismatch
- One errored and other didn't → mismatch, flag behavior gap
- Both errored → match if error kinds align

## Do NOT compare
Timestamps, random IDs, process IDs, memory addresses, file paths
containing source/rebuild dir names. Normalize before diffing.
