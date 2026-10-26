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

## Verification
Python fails verification automatically if any [S#] doesn't resolve, regardless of the model's verdict.
