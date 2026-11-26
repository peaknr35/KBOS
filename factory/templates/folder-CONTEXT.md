# <path> — <one-line job>

## Purpose
<What this folder owns, in 1–2 sentences.>

## Start here
- `<file>` — <why you'd open it first>

## File map
| File | Owns |
|---|---|
| `<file>` | <one line> |

## Inputs → outputs
<What comes in (types/tables/files) and what goes out.>

## May depend on / must not
- May use: <modules>
- Must not import: <modules>

## Invariants
- <rule that must always hold>

## Work here (the contract)
- **Load:** <this file, then only the file(s) a change needs>.
- **Skip:** <folders and files that would waste tokens here>.
- **Process:**
    1. <reproduce in a test first>
    2. <the change, in this folder only>
    3. <run Verify>
- **Outputs:** <what a change here produces, and where>.
- **Human check:** <who checks what, and what counts as a pass>
- **System role:** <the stock this folder holds, and the feedback loop it is part of (closed or waiting on a person)>

## Verify
`<exact test command>`

## Read next only if needed
- <doc> — <when>
Skip: <folders that would waste tokens>
