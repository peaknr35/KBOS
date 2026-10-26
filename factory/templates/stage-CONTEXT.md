# Stage NN — <name>

## Purpose
<One job.>

## Inputs
- Working (this run): <artifact kind from earlier stage>
- Reference (every run): `../../references/<file>.md`
Do NOT load: <what would bias or waste tokens>

## Tools
- <tool name> — <when allowed>

## Outputs
- `<kind>` artifact validated against `output.schema.json`, written to `data/runs/<run-id>/`

## Stop conditions
- <done when…>
- Budget exhausted → finish with what you have and record gaps.
- Need a human decision → `{"ask": "..."}`.

## Verification
- <observable check Python or the verifier performs>
