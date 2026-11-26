# Stage 04 — Verify (verifier)

## Purpose
Check the report against the spec and the cited evidence before it reaches the user.

## Inputs
- Working: approved spec; report; the evidence items it cites; Python's deterministic citation-check results.
Do NOT load: the web or new sources — you judge, you don't research.

## Tools
None.

## Outputs
`verification` (factory/contracts/verification.schema.json): passed, issues[] typed as
`missing_evidence | unsupported_claim | citation | requirement`, notes.

## Stop conditions
One pass.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../01-scope/`, `../02-retrieve/`, `../03-write/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verification
Python fails verification automatically if any [S#] doesn't resolve, regardless of the model's verdict.
