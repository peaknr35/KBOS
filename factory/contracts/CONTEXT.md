# contracts/ — the shapes that cross boundaries

## Purpose
JSON Schemas for every object passed between stages, services, and the dashboard. Python validates stage outputs
against these (`runtime/schemas.py`); the dashboard's TypeScript types mirror them (`app/web/src/lib/types.ts`).

| Schema | Produced by | Consumed by |
|---|---|---|
| `spec.schema.json` | director (stage 01) | researchers, writer, verifier, human approval |
| `evidence.schema.json` | researcher (stage 02) | writer, verifier |
| `report.schema.json` | writer (stage 03) | verifier, dashboard, Docs export |
| `verification.schema.json` | verifier (stage 04) | scheduler (repair/blocked), dashboard |
| `memory-proposal.schema.json` | `memory.Decision` | chat `done` event, Memory screen |
| `event.schema.json` | `runtime/events.py` | SSE, Workers/Research screens, `kbos monitor` |
| `graph.schema.json` | `graphify/model.py` (`graph.json`) | `graphify/query.py`, `graph.html` viewer, MCP `graph_*`, anyone reading graph.json |
| `context-manifest.schema.json` | `context/compiler.py` | stored as an artifact per model call (debug, compare) |

## Rules
- Change a schema → update its producer, its consumers, and the TS type in the same change.
- Additive changes only for shipped schemas; breaking changes bump `workflow_version`.
