# history/milestones/M75-icm-on-ingest/ — ICM on ingest

## Purpose
The spec for giving every ingested folder an ICM map, and a move plan the owner approves folder by folder.

## File map
| File | Owns |
|---|---|
| `spec.md` | why, the owner's decision, what it does, what's out, how it is verified |

## Work here (the contract)
- **Load:** `spec.md`.
- **Skip:** other milestones; `data/`.
- **Process:** change the spec only with the owner's word; record a built part with its date.
- **Outputs:** the spec and its status.
- **Human check:** the owner approves each move group before any file moves.
- **System role:** a balancing loop on folder mess: ingest maps it, the owner's approvals move it into shape, the next ingest maps the result.
