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

## Work here (the contract)
- **Load:** this file, then the one template you will copy. If the task is in a subfolder (`blueprint/`, `next-yes/`, `spec/`, `troubleshooting/`, `vault/`…), read that folder's guide next and stop reading here.
- **Skip:** `../config/`, `../contracts/`, `../kits/`, `../playbooks/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.

## Verification
- <observable check Python or the verifier performs>
